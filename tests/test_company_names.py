import pytest

from app import create_app
from app.company_names import COMPANY_NAMES, suggest_name
from app.constants import TEAM_NAME_MAX_CHARS
from app.extensions import db


@pytest.fixture
def app():
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "TESTING": True, "WTF_CSRF_ENABLED": False})
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def test_there_are_150_unique_names_that_fit_the_limit():
    assert len(COMPANY_NAMES) == 150
    assert len(set(COMPANY_NAMES)) == 150
    assert all(1 <= len(n) <= TEAM_NAME_MAX_CHARS for n in COMPANY_NAMES)
    assert all(n == n.strip() for n in COMPANY_NAMES)


def test_suggest_name_comes_from_the_list():
    assert all(suggest_name() in COMPANY_NAMES for _ in range(50))


def test_the_setup_screen_starts_with_a_suggested_name(client):
    page = client.get("/sandbox/").data.decode()
    value = page.split('id="team_name"')[1].split('value="')[1].split('"')[0]
    assert value in COMPANY_NAMES
    # and Market Shifts has the same
    page = client.get("/sandbox/market-shifts").data.decode()
    assert page.split('id="team_name"')[1].split('value="')[1].split('"')[0] in COMPANY_NAMES


def test_opponent_count_picks_that_many_bots_in_order(app, client):
    # The setup screen asks HOW MANY computer opponents (1-4), not which ones.
    from app.blueprints.sandbox import BOT_ORDER, _requested_profiles
    from werkzeug.datastructures import MultiDict
    for n in (1, 2, 3, 4):
        assert _requested_profiles(MultiDict({"opponents": str(n)})) == list(BOT_ORDER[:n])
    assert _requested_profiles(MultiDict({"opponents": "9"})) == list(BOT_ORDER)      # clamped
    assert _requested_profiles(MultiDict()) == list(BOT_ORDER)                         # empty -> full field
    # the teacher's per-bot tick boxes still work
    assert _requested_profiles(MultiDict({"bot_marketing": "on"})) == ["marketing"]


def test_starting_a_game_with_two_opponents_makes_three_companies(app, client):
    from app.models import Firm, World
    resp = client.post("/sandbox/new", data={"team_name": "Ember Audio", "opponents": "2"})
    assert resp.status_code in (302, 303)
    world = World.query.filter_by(mode="sandbox").order_by(World.id.desc()).first()
    assert Firm.query.filter_by(world_id=world.id).count() == 3
