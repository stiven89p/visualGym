"""Punta a punta con los tres roles: admin, entrenador y socio de un gimnasio, y otro gimnasio
que no debe ver nada del primero. Todo pasa por HTTP, como lo harían el panel y la app."""

import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.main import app
from app.models import Gym, Notice, Role
from app.models.notices import NOTICE_INACTIVITY
from app.web.session import CSRF_COOKIE
from tests.conftest import PASSWORD, login, make_user
from tests.test_panel import panel_login

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    yield tmp_path


@pytest.fixture
async def browsers(db: AsyncSession) -> AsyncIterator[dict[str, AsyncClient]]:
    """Un cliente por persona: cada uno con sus propias cookies, como navegadores distintos."""
    names = ("admin", "coach", "app", "admin2", "coach2", "app2")
    clients = {
        n: AsyncClient(transport=ASGITransport(app=app), base_url="http://test") for n in names
    }
    yield clients
    for c in clients.values():
        await c.aclose()


def csrf(c: AsyncClient) -> str:
    return c.cookies[CSRF_COOKIE]


async def register(c: AsyncClient, codigo: str, nombre: str, email: str) -> dict[str, str]:
    r = await c.post(
        "/api/v1/auth/register",
        json={"codigo_gimnasio": codigo, "nombre": nombre, "email": email, "password": PASSWORD},
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_full_flow_with_three_roles(
    db: AsyncSession, gym: Gym, other_gym: Gym, browsers: dict[str, AsyncClient], media: Path
) -> None:
    admin, coach, phone = browsers["admin"], browsers["coach"], browsers["app"]
    await make_user(db, gym, Role.ADMIN, "admin.demo@example.com")
    await make_user(db, gym, Role.ENTRENADOR, "entrenador.demo@example.com")

    # 1. El administrador cambia la marca del gimnasio en el panel.
    assert await panel_login(admin, "admin.demo@example.com") == 303
    r = await admin.post(
        "/panel/marca",
        data={"csrf_token": csrf(admin), "nombre": "Gimnasio Central", "color_acento": "#5CC8FF"},
        files={"logo": ("logo.png", PNG, "image/png")},
    )
    assert (r.status_code, r.headers["location"]) == (303, "/panel/marca")
    assert "Marca guardada." in (await admin.get("/panel/marca")).text

    # 2. El entrenador crea un ejercicio y un plan con la API.
    staff = await login(coach, "entrenador.demo@example.com")
    r = await coach.post(
        "/api/v1/exercises",
        json={"nombre": "Sentadilla", "grupo_muscular": "Piernas", "equipo": "Barra"},
        headers=staff,
    )
    assert r.status_code == 201, r.text
    exercise_id = r.json()["id"]
    r = await coach.post(
        "/api/v1/plans", json={"nombre": "Piernas A", "sesiones_por_semana": 3}, headers=staff
    )
    assert r.status_code == 201, r.text
    plan_id = r.json()["id"]
    r = await coach.post(
        f"/api/v1/plans/{plan_id}/exercises",
        json={"exercise_id": exercise_id, "series": 3, "reps": "8", "peso_objetivo_kg": "60"},
        headers=staff,
    )
    assert r.status_code == 201, r.text

    # 3. Un socio se inscribe con el código del gimnasio; el entrenador le asigna el plan
    #    desde el panel.
    await register(phone, "DEMO01", "Laura Gómez", "laura@example.com")
    socio = await login(phone, "laura@example.com")
    me = (await phone.get("/api/v1/me", headers=socio)).json()
    assert me["rol"] == "socio" and me["gym"]["nombre"] == "Gimnasio Central"

    assert await panel_login(coach, "entrenador.demo@example.com") == 303
    r = await coach.post(
        f"/panel/socios/{me['id']}/plan", data={"csrf_token": csrf(coach), "plan_id": plan_id}
    )
    assert r.status_code == 303, r.text

    # 4. La app lee la marca y el plan.
    branding = (await phone.get("/api/v1/gym/branding", headers=socio)).json()
    assert branding["nombre"] == "Gimnasio Central"
    assert branding["color_acento"] == "#5CC8FF"
    assert branding["logo_url"] and branding["logo_url"].startswith("/media/")
    logo = await phone.get(branding["logo_url"])
    assert logo.status_code == 200 and logo.content == PNG

    plan = (await phone.get("/api/v1/me/plan", headers=socio)).json()["plan"]
    assert plan["id"] == plan_id and plan["nombre"] == "Piernas A"
    assert [e["nombre"] for e in plan["ejercicios"]] == ["Sentadilla"]
    row = plan["ejercicios"][0]
    assert row["series"] == 3 and row["ultima"] is None

    # 5. Entrena sin conexión y sube la sesión; reenviar el mismo lote no duplica nada.
    start = datetime.now(UTC) - timedelta(minutes=2)
    session_id = uuid.uuid4()
    set_ids = [uuid.uuid4() for _ in range(3)]
    batch = {
        "sesiones": [
            {
                "id": str(session_id),
                "plan_id": plan_id,
                "iniciada_en": start.isoformat(),
                "terminada_en": (start + timedelta(minutes=1)).isoformat(),
            }
        ],
        "series": [
            {
                "id": str(sid),
                "session_id": str(session_id),
                "exercise_id": exercise_id,
                "n_serie": n,
                "peso_kg": str(60 + 5 * (n - 1)),
                "reps": 8,
                "hecha_en": (start + timedelta(seconds=10 * n)).isoformat(),
            }
            for n, sid in enumerate(set_ids, start=1)
        ],
    }
    for _ in range(2):
        r = await phone.post("/api/v1/sync", json=batch, headers=socio)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["sesiones"] == [str(session_id)]
        assert sorted(body["series"]) == sorted(str(s) for s in set_ids)
        assert body["rechazadas"] == []

    # 6. Progreso y semana de hoy con lo que subió.
    progress = (await phone.get("/api/v1/me/progress", headers=socio)).json()
    assert progress["sesiones_mes"] == 1
    assert progress["objetivo_semana"] == 3
    assert sum(w["sesiones"] for w in progress["semanas"]) == 1
    [squat] = progress["ejercicios"]
    assert squat["nombre"] == "Sentadilla" and float(squat["mejor_kg"]) == 70

    today = (await phone.get("/api/v1/me/today?tz=America/Bogota", headers=socio)).json()
    assert today["plan"]["id"] == plan_id
    assert today["semana"]["hechas"] == 1 and today["semana"]["objetivo"] == 3
    assert today["ultima_sesion"] is not None

    # La última serie aparece como referencia en el plan.
    plan = (await phone.get("/api/v1/me/plan", headers=socio)).json()["plan"]
    assert plan["ejercicios"][0]["ultima"] == {"peso_kg": "70.00", "reps": 8}

    # 7. El entrenador ve al socio con su plan y su adherencia.
    page = (await coach.get("/panel/socios")).text
    assert "Laura Gómez" in page and "Piernas A" in page
    assert "Adherencia" in page and "Última sesión: hoy" in page

    # 8. El administrador ve el resumen y envía un aviso.
    page = (await admin.get("/panel/resumen")).text
    assert "Resumen del gimnasio" in page
    # Laura entrenó hoy: cuenta en la asistencia y no aparece entre los que no vienen.
    assert "socio ha entrenado" in page and "Laura" not in page
    page = (await admin.get("/panel/admin/socios")).text
    assert "laura@example.com" in page and "1 inscritos · 1 activos" in page
    r = await admin.post(f"/panel/socios/{me['id']}/aviso", data={"csrf_token": csrf(admin)})
    assert (r.status_code, r.headers["location"]) == (303, "/panel/resumen")
    notices = (await db.scalars(select(Notice).where(Notice.socio_id == uuid.UUID(me["id"])))).all()
    assert [(n.gym_id, n.tipo) for n in notices] == [(gym.id, NOTICE_INACTIVITY)]
    admin_api = await login(admin, "admin.demo@example.com")
    overview = (await admin.get("/api/v1/stats/overview", headers=admin_api)).json()
    assert (overview["socios"], overview["activos"], overview["hoy"]) == (1, 1, 1)

    # 9. Otro gimnasio no ve nada de este.
    await isolation_checks(
        db,
        other_gym,
        browsers,
        socio_id=me["id"],
        plan_id=plan_id,
        exercise_id=exercise_id,
        session_id=session_id,
    )


async def isolation_checks(
    db: AsyncSession,
    other_gym: Gym,
    browsers: dict[str, AsyncClient],
    *,
    socio_id: str,
    plan_id: str,
    exercise_id: str,
    session_id: uuid.UUID,
) -> None:
    admin2, coach2, phone2 = browsers["admin2"], browsers["coach2"], browsers["app2"]
    await make_user(db, other_gym, Role.ADMIN, "admin.titan@example.com")
    await make_user(db, other_gym, Role.ENTRENADOR, "entrenador.titan@example.com")

    # Entrenador de Titan: API.
    staff2 = await login(coach2, "entrenador.titan@example.com")
    assert (await coach2.get("/api/v1/exercises", headers=staff2)).json() == []
    assert (await coach2.get("/api/v1/plans", headers=staff2)).json() == []
    assert (await coach2.get("/api/v1/members", headers=staff2)).json() == []
    assert (await coach2.get(f"/api/v1/plans/{plan_id}", headers=staff2)).status_code == 404
    assert (await coach2.get(f"/api/v1/members/{socio_id}", headers=staff2)).status_code == 404
    r = await coach2.post(
        f"/api/v1/plans/{plan_id}/assign", json={"socio_id": socio_id}, headers=staff2
    )
    assert r.status_code == 404
    r = await coach2.put(
        f"/api/v1/exercises/{exercise_id}",
        json={"nombre": "X", "grupo_muscular": "Core", "equipo": "X"},
        headers=staff2,
    )
    assert r.status_code == 404

    # Entrenador de Titan: panel.
    assert await panel_login(coach2, "entrenador.titan@example.com") == 303
    for path in ("/panel/socios", "/panel/planes", "/panel/ejercicios"):
        page = (await coach2.get(path)).text
        assert "Laura" not in page and "Piernas A" not in page and "Sentadilla" not in page
    page = (await coach2.get(f"/panel/socios?sel={socio_id}")).text
    assert "Laura" not in page
    r = await coach2.post(
        f"/panel/socios/{socio_id}/plan", data={"csrf_token": csrf(coach2), "plan_id": plan_id}
    )
    assert r.status_code == 404

    # Administrador de Titan.
    admin2_api = await login(admin2, "admin.titan@example.com")
    overview = (await admin2.get("/api/v1/stats/overview", headers=admin2_api)).json()
    assert (overview["socios"], overview["activos"], overview["hoy"]) == (0, 0, 0)
    r = await admin2.post(f"/api/v1/members/{socio_id}/notice", headers=admin2_api)
    assert r.status_code == 404
    assert await panel_login(admin2, "admin.titan@example.com") == 303
    for path in ("/panel/resumen", "/panel/admin/socios"):
        assert "Laura" not in (await admin2.get(path)).text
    r = await admin2.post(f"/panel/socios/{socio_id}/aviso", data={"csrf_token": csrf(admin2)})
    assert r.status_code == 404
    marca = (await admin2.get("/panel/marca")).text
    assert "Titan Fitness" in marca and "Gimnasio Central" not in marca

    # Socio de Titan: su marca, sin plan y sin poder tocar la sesión del otro gimnasio.
    socio2 = await register(phone2, "TITAN2", "Pedro Ruiz", "pedro@example.com")
    branding = (await phone2.get("/api/v1/gym/branding", headers=socio2)).json()
    assert branding["nombre"] == "Titan Fitness" and branding["logo_url"] is None
    assert (await phone2.get("/api/v1/me/plan", headers=socio2)).json() == {"plan": None}
    progress = (await phone2.get("/api/v1/me/progress", headers=socio2)).json()
    assert progress["sesiones_mes"] == 0 and progress["ejercicios"] == []

    now = datetime.now(UTC).isoformat()
    r = await phone2.post(
        "/api/v1/sync",
        json={
            "sesiones": [{"id": str(session_id), "plan_id": plan_id, "iniciada_en": now}],
            "series": [
                {
                    "id": str(uuid.uuid4()),
                    "session_id": str(session_id),
                    "exercise_id": exercise_id,
                    "n_serie": 1,
                    "reps": 1,
                    "hecha_en": now,
                }
            ],
        },
        headers=socio2,
    )
    assert r.status_code == 200, r.text
    assert r.json()["sesiones"] == [] and r.json()["series"] == []
    assert len(r.json()["rechazadas"]) == 2
    # Y la sesión de Laura sigue intacta.
    progress = (await phone2.get("/api/v1/me/progress", headers=socio2)).json()
    assert progress["sesiones_mes"] == 0
