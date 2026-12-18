"""Who fills which slot, and the teacher's control of the team limit.

Students never pick a slot number: two who chose "Firm 1" at the same moment
left one of them bounced (2026-12-15). The number of slots is the game's cap,
and only the teacher changes it, by adding or removing a slot or a bot, until
Round 1 is processed.
"""

from app.constants import MAX_FIRMS
from app.extensions import db
from app.models import Firm, RoundDecision, World
from tests.test_routes import app, client, create_world, submit_decision, teacher_login  # noqa: F401 -- fixtures


def sign_up(client, world_id, name, badge, password="secret123"):
    return client.post(f"/register/{world_id}", data={
        "team_name": name, "password": password, "avatar": "factory-01.png",
        "badge": f"logo-{badge:02d}.png", "product_icon": "headphone-01.png",
    })


def firms(app, world_id):
    with app.app_context():
        return Firm.query.filter_by(world_id=world_id).order_by(Firm.slot_number).all()


def cap(app, world_id):
    with app.app_context():
        return db.session.get(World, world_id).planned_firm_slots


def add(client, world_id, kind="slot", profile=""):
    return client.post(f"/teacher/worlds/{world_id}/teams/add",
                       data={"kind": kind, "profile": profile}, follow_redirects=True)


def remove(client, world_id, firm_id=None):
    data = {} if firm_id is None else {"firm_id": str(firm_id)}
    return client.post(f"/teacher/worlds/{world_id}/teams/remove", data=data, follow_redirects=True)


def test_students_fill_slots_in_order_without_picking_one(app, client):
    world_id = create_world(client, slots=2)
    client.get("/teacher/logout")
    sign_up(client, world_id, "First", 1)
    client.get("/logout")
    sign_up(client, world_id, "Second", 2)
    assert [f.team_name for f in firms(app, world_id)] == ["First", "Second"]


def test_two_students_who_opened_the_same_old_slot_page_both_get_in(app, client):
    world_id = create_world(client, slots=2)
    slot_one = firms(app, world_id)[0].id
    client.get("/teacher/logout")
    for name, badge in (("First", 1), ("Second", 2)):
        resp = client.post(f"/register/{world_id}/{slot_one}", data={
            "team_name": name, "password": "secret123", "avatar": "factory-01.png",
            "badge": f"logo-{badge:02d}.png", "product_icon": "headphone-01.png",
        })
        assert resp.status_code == 302 and "/firm" in resp.headers["Location"]
        client.get("/logout")
    first, second = firms(app, world_id)
    assert (first.team_name, second.team_name) == ("First", "Second")
    with app.app_context():
        assert db.session.get(Firm, first.id).check_password("secret123")


def test_a_full_game_turns_students_away_and_never_grows(app, client):
    world_id = create_world(client, slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "First", 1)
    client.get("/logout")

    page = client.get(f"/login/{world_id}").data.decode()
    assert "This game is full. Tell your teacher." in page and "Create Your Team</a>" not in page
    resp = sign_up(client, world_id, "Late", 2)
    assert "This game is full" in resp.data.decode()
    assert [f.team_name for f in firms(app, world_id)] == ["First"]
    assert cap(app, world_id) == 1


def test_double_submitting_logs_the_team_in_instead_of_making_two(app, client):
    world_id = create_world(client, slots=3)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Twice", 1)
    resp = sign_up(client, world_id, "Twice", 1)
    assert resp.status_code == 302 and "/firm" in resp.headers["Location"]
    assert [f.team_name for f in firms(app, world_id) if f.is_registered] == ["Twice"]


def test_the_same_name_with_another_password_is_refused(app, client):
    world_id = create_world(client, slots=3)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Taken", 1)
    client.get("/logout")
    resp = sign_up(client, world_id, "Taken", 2, password="different")
    assert "already taken" in resp.data.decode()
    assert len([f for f in firms(app, world_id) if f.is_registered]) == 1


def test_teacher_raises_the_limit_with_a_slot_or_a_bot(app, client):
    world_id = create_world(client, slots=1)
    add(client, world_id)
    add(client, world_id, kind="bot", profile="elite")
    rows = firms(app, world_id)
    assert cap(app, world_id) == 3 == len(rows)
    assert [f.slot_number for f in rows] == [1, 2, 3]
    assert rows[1].team_name is None and rows[2].bot_profile == "elite" and rows[2].is_registered


def test_the_limit_stops_at_ten(app, client):
    assert MAX_FIRMS == 10
    world_id = create_world(client, slots=10)
    assert "limit of 10 teams" in add(client, world_id).data.decode()
    assert cap(app, world_id) == 10
    teacher_login(client)
    client.post("/teacher/worlds", data={"name": "Too Big", "planned_firm_slots": "11"})
    with app.app_context():
        assert World.query.filter_by(name="Too Big").first() is None


def test_ten_teams_can_all_sign_up_with_different_logos(app, client):
    world_id = create_world(client, slots=10)
    client.get("/teacher/logout")
    for n in range(1, 11):
        sign_up(client, world_id, f"Team {n}", n)
        client.get("/logout")
    assert sum(f.is_registered for f in firms(app, world_id)) == 10


def test_removing_an_open_slot_never_removes_a_team(app, client):
    world_id = create_world(client, slots=2)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Stays", 1)
    client.get("/logout")
    teacher_login(client)
    remove(client, world_id)
    assert [f.team_name for f in firms(app, world_id)] == ["Stays"] and cap(app, world_id) == 1
    remove(client, world_id)
    assert cap(app, world_id) == 1


def test_teacher_removes_a_joined_team_and_its_submission(app, client):
    world_id = create_world(client, slots=2)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Goes", 1)
    submit_decision(client)
    client.get("/logout")
    teacher_login(client)
    target = firms(app, world_id)[0].id
    remove(client, world_id, target)
    assert [f.team_name for f in firms(app, world_id)] == [None]
    with app.app_context():
        assert RoundDecision.query.filter_by(firm_id=target).count() == 0


def test_teams_are_fixed_once_round_one_is_processed(app, client):
    world_id = create_world(client, slots=3)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Playing", 1)
    submit_decision(client)
    client.get("/logout")
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")
    assert "after Round 1" in add(client, world_id).data.decode()
    assert "after Round 1" in remove(client, world_id).data.decode()
    assert cap(app, world_id) == 3 == len(firms(app, world_id))
    assert "+ Add Open Slot" not in client.get(f"/teacher/worlds/{world_id}").data.decode()


def test_a_student_cannot_change_the_limit(app, client):
    world_id = create_world(client, slots=1)
    client.get("/teacher/logout")
    add(client, world_id)
    remove(client, world_id, firms(app, world_id)[0].id)
    assert cap(app, world_id) == 1 == len(firms(app, world_id))


def test_game_page_controls_survive_quotes_in_a_team_name(app, client):
    world_id = create_world(client, slots=2)
    client.get("/teacher/logout")
    sign_up(client, world_id, 'The "Loud" Co', 1)
    client.get("/logout")
    teacher_login(client)
    page = client.get(f"/teacher/worlds/{world_id}").data.decode()
    assert "+ Add Open Slot" in page and "+ Add Bot" in page
    # Escaped, so the name's quotes don't end the onsubmit attribute early.
    assert "return confirm('Remove ' + &#34;" in page
    assert "return confirm('Reset the password for ' + &#34;" in page


# --------------------------------------------------------------------------- #
# Viewers: teammates who watch with the team's watch code and change nothing.
# --------------------------------------------------------------------------- #

def _team_with_code(app, client, slots=2):
    from app.auth import watch_code
    world_id = create_world(client, slots=slots)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    client.get("/logout")
    with app.test_request_context():
        firm = Firm.query.filter_by(world_id=world_id, team_name="Players").first()
        return world_id, firm.id, watch_code(firm)


def watch(client, world_id, firm_id, code):
    return client.post(f"/watch/{world_id}/{firm_id}", data={"code": code})


def test_the_team_sees_its_watch_code_and_the_teacher_does_too(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    assert len(code) == 6 and code.isdigit()
    client.post(f"/login/{world_id}/{firm_id}", data={"password": "secret123"})
    assert f"<b>{code}</b>" in client.get("/firm").data.decode()
    client.get("/logout")
    teacher_login(client)
    assert code in client.get(f"/teacher/worlds/{world_id}").data.decode()


def test_a_viewer_sees_the_dashboard_with_the_form_frozen(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    resp = watch(client, world_id, firm_id, code)
    assert resp.status_code == 302 and "/firm" in resp.headers["Location"]
    body = client.get("/firm").data.decode()
    assert "Watching Players." in body
    assert 'class="viewer-lock" disabled inert' in body and 'id="decision-form"' in body
    assert code not in body and "Show watch code" not in body
    assert client.get("/market").status_code == 200
    assert client.get("/market/intel").status_code == 200


def test_a_viewer_cannot_submit_even_by_posting_directly(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    watch(client, world_id, firm_id, code)
    submit_decision(client)
    with app.app_context():
        assert RoundDecision.query.filter_by(firm_id=firm_id).count() == 0
    assert "Only the team itself can make changes" in client.get("/firm").data.decode()


def test_logging_in_with_the_password_is_not_view_only(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    watch(client, world_id, firm_id, code)
    client.post(f"/login/{world_id}/{firm_id}", data={"password": "secret123"})
    body = client.get("/firm").data.decode()
    assert "viewer-lock" not in body and "Watching Players." not in body
    submit_decision(client)
    with app.app_context():
        assert RoundDecision.query.filter_by(firm_id=firm_id).count() == 1


def test_a_wrong_code_lets_nobody_in(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    wrong = "000000" if code != "000000" else "111111"
    assert "isn&#39;t right" in watch(client, world_id, firm_id, wrong).data.decode()
    assert client.get("/firm").status_code == 302


def test_a_password_reset_changes_the_watch_code(app, client):
    from app.auth import watch_code
    world_id, firm_id, code = _team_with_code(app, client)
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/firms/{firm_id}/reset-password")
    with app.test_request_context():
        assert watch_code(db.session.get(Firm, firm_id)) != code


def test_the_team_list_offers_watch_for_teams_but_not_bots(app, client):
    world_id, firm_id, _ = _team_with_code(app, client, slots=2)
    teacher_login(client)
    add(client, world_id, kind="bot", profile="elite")
    client.get("/teacher/logout")
    page = client.get(f"/login/{world_id}").data.decode()
    assert page.count(">Watch</a>") == 1
    bot_id = firms(app, world_id)[-1].id
    assert client.get(f"/watch/{world_id}/{bot_id}").status_code == 302


# --------------------------------------------------------------------------- #
# The teacher's submission checklist, which refreshes itself.
# --------------------------------------------------------------------------- #

def test_the_checklist_updates_and_counts_only_people(app, client):
    world_id = create_world(client, slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)     # before the bot, which picks a random badge

    teacher_login(client)
    add(client, world_id, kind="bot", profile="elite")
    url = f"/teacher/worlds/{world_id}/who-in"
    before = client.get(url).data.decode()
    assert "<b>0 of 1</b>" in before and "Waiting" in before and "Bot" in before
    assert "<html" not in before                      # the list alone, not a page
    assert f'data-url="{url}"' in client.get(f"/teacher/worlds/{world_id}").data.decode()

    submit_decision(client)
    after = client.get(url).data.decode()
    assert "<b>1 of 1</b>" in after and "Submitted" in after


def test_the_checklist_stops_once_the_round_is_processed_and_is_teacher_only(app, client):
    world_id = create_world(client, slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    submit_decision(client)
    url = f"/teacher/worlds/{world_id}/who-in"
    assert client.get(url).status_code == 302          # a team can't read it
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")
    assert client.get(url).status_code == 204


def test_the_roster_signature_changes_when_a_team_joins(app, client):
    import re
    world_id = create_world(client, slots=2)
    url = f"/teacher/worlds/{world_id}/who-in"
    before = re.search(r'data-sig="([^"]*)"', client.get(url).data.decode()).group(1)
    client.get("/teacher/logout")
    assert 'http-equiv="refresh"' in client.get(f"/login/{world_id}").data.decode()
    sign_up(client, world_id, "Players", 1)
    teacher_login(client)
    after = re.search(r'data-sig="([^"]*)"', client.get(url).data.decode()).group(1)
    assert before != after


def test_the_watch_code_is_closed_until_tapped(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    client.post(f"/login/{world_id}/{firm_id}", data={"password": "secret123"})
    body = client.get("/firm").data.decode()
    assert '<details class="watch-code">' in body          # closed: no "open" attribute
    for page in (f"/login/{world_id}", "/market", "/market/intel"):
        assert code not in client.get(page, follow_redirects=True).data.decode()


def test_a_password_reset_signs_viewers_out(app, client):
    world_id, firm_id, code = _team_with_code(app, client)
    watcher = app.test_client()
    watch(watcher, world_id, firm_id, code)
    assert watcher.get("/market").status_code == 200
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/firms/{firm_id}/reset-password")
    assert watcher.get("/market").status_code == 302


def test_a_world_can_be_deleted_from_the_dashboard_list(app, client):
    keep = create_world(client, name="Keep", slots=2)
    gone = create_world(client, name="Gone", slots=2)
    page = client.get("/teacher/").data.decode()
    assert f'action="/teacher/worlds/{gone}/delete"' in page
    resp = client.post(f"/teacher/worlds/{gone}/delete", data={"from_list": "latest"})
    assert resp.headers["Location"].endswith("/teacher/#your-worlds")
    with app.app_context():
        assert db.session.get(World, gone) is None and db.session.get(World, keep) is not None


def test_closing_the_round_opens_the_reveal_for_the_teacher(app, client):
    world_id = create_world(client, name="Reveal", slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    submit_decision(client)
    teacher_login(client)
    closed = client.post(f"/teacher/worlds/{world_id}/advance")
    assert closed.headers["Location"].endswith(f"/teacher/worlds/{world_id}/present")
    assert client.get(closed.headers["Location"]).status_code == 200
    opened = client.post(f"/teacher/worlds/{world_id}/advance")          # Open Round 2
    assert opened.headers["Location"].endswith(f"/teacher/worlds/{world_id}")


def test_a_waiting_team_checks_the_round_status(app, client):
    import json
    world_id = create_world(client, name="Status", slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    assert client.get("/firm/round-status").get_json() == {"round": 1, "status": "collecting"}
    form = client.get("/firm").data.decode()
    assert "/firm/round-status" in form and "setInterval(check, 10000)" in form   # the open form follows the teacher too
    submit_decision(client)
    body = client.get("/firm").data.decode()
    assert "/firm/round-status" in body and "<noscript><meta http-equiv=\"refresh\"" in body
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")
    assert client.get("/firm/round-status").get_json()["status"] == "transition"
    client.get("/logout")
    assert client.get("/firm/round-status").status_code == 302                 # not for the signed-out


def test_a_team_reading_its_results_moves_on_when_the_next_round_opens(app, client):
    world_id = create_world(client, name="Reading", slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    submit_decision(client)
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")                  # close Round 1
    client.get("/teacher/logout")
    client.get("/firm/standings")                                        # the board, once; then the results card
    page = client.get("/firm").data.decode()                             # then the results card
    assert "/firm/round-status" in page and "setInterval(check, 10000)" in page
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")                  # open Round 2
    client.get("/teacher/logout")
    assert client.get("/firm/round-status").get_json() == {"round": 2, "status": "collecting"}


def test_a_team_still_on_its_form_moves_on_when_the_round_closes(app, client):
    world_id = create_world(client, name="Form", slots=1)
    client.get("/teacher/logout")
    sign_up(client, world_id, "Players", 1)
    assert "decision-form" in client.get("/firm").data.decode()           # never submits
    assert client.get("/firm/round-status").get_json()["status"] == "collecting"
    teacher_login(client)
    client.post(f"/teacher/worlds/{world_id}/advance")                  # close Round 1
    assert client.get("/firm/round-status").get_json() == {"round": 1, "status": "transition"}
    client.get("/teacher/logout")
    assert client.get("/firm").headers["Location"].endswith("/firm/standings")
