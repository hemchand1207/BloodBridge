import pytest
import boto3
from moto import mock_aws
from app import create_app, account, uid
from storage import Local, Dynamo, record, Conflict

PW = "synthetic_testing_only"


@pytest.fixture(params=["sqlite", "dynamo"])
def db(request, tmp_path, monkeypatch):
    monkeypatch.delenv("BB_TABLE", raising=False)
    monkeypatch.setenv("BB_SECRET", "test-secret")
    if request.param == "sqlite":
        yield Local(tmp_path / "test.db")
    else:
        with mock_aws():
            client = boto3.client("dynamodb", region_name="us-east-1")
            client.create_table(
                TableName="Bridge",
                BillingMode="PAY_PER_REQUEST",
                AttributeDefinitions=[
                    dict(AttributeName=k, AttributeType="S") for k in ("pk", "sk")
                ],
                KeySchema=[
                    dict(AttributeName="pk", KeyType="HASH"),
                    dict(AttributeName="sk", KeyType="RANGE"),
                ],
            )
            yield Dynamo("Bridge", "us-east-1")


def post(c, path="/action", row=None, status=302, **kw):
    with c.session_transaction() as s:
        kw["csrf"] = s["csrf"]
    if row:
        kw.update(id=row["id"], rev=row["rev"])
    r = c.post(path, data=kw)
    assert r.status_code == status
    return r


def login(db, role, name="example"):
    app = create_app(db)
    app.testing = True
    c = app.test_client()
    assert c.get("/").status_code == 200
    email = name + role + "@example.org"
    if role == "admin":
        db.commit(account(email, PW, name, role))
        post(c, "/login", email=email, password=PW)
    else:
        post(c, "/register", email=email, password=PW, name=name, role=role, group="O+")
    assert b"workspace" in c.get("/").data
    return c


def test_permissions(db):
    c = login(db, "recipient")
    assert c.post("/action", data={"op": "add"}).status_code == 400
    post(c, op="add", status=403)
    post(c, "/logout")
    c.get("/")
    post(c, "/register", role="admin", email="bad@example.org", password=PW, name="bad")
    assert not db.get("user", "bad@example.org")
    assert c.get("/health").json == {"status": "ok"}


def test_requests(db):
    a = login(db, "admin")
    r = login(db, "recipient")
    d = login(db, "donor")
    post(d, op="alerts")
    token = uid()
    data = dict(
        token=token,
        units=2,
        op="submit",
        group="O+",
        hospital="Test centre",
        priority="Urgent",
    )
    post(r, **data)
    post(r, **data)
    assert len(db.list("request")) == 1
    assert d.get("/alerts").json == [] and a.get("/alerts").json == ["O+"]
    row = lambda: db.get("request", token)
    other = login(db, "recipient", "other")
    assert b"Test centre" not in other.get("/").data
    post(other, row=row(), op="withdraw", status=403)
    post(a, row=row(), op="verify")
    assert d.get("/alerts").json == ["O+"]
    assert b"Test centre" not in d.get("/").data
    db.commit(
        record("unit", "OLD", group="O+", expiry="2000-01-01T00:00", status="Available")
    )
    for code, group in [("ONE", "O+"), ("TWO", "O+"), ("BAD", "B-")]:
        post(
            a,
            op="add",
            code=code,
            group=group,
            time="2099-01-01T10:00",
            confirmed="yes",
        )
    assert b"Record issue" in a.get("/").data
    for codes in ["ONE OLD", "ONE BAD", "ONE ONE", "ONE"]:
        post(a, row=row(), op="issue", codes=codes, confirmed="yes")
        assert db.get("unit", "ONE")["status"] == "Available"
    post(a, row=row(), op="issue", codes="ONE TWO", confirmed="yes")
    assert row()["status"] == "Issued" and d.get("/alerts").json == []
    assert db.get("unit", "TWO")["status"] == "Issued"
    assert b"Issued" in r.get("/").data


def test_visits(db, monkeypatch):
    a = login(db, "admin")
    d = login(db, "donor")
    other = login(db, "donor", "second")
    time = "2099-01-01T12:00"
    post(a, op="publish", time=time)
    slot = lambda: db.get("slot", time)
    old = slot()
    post(d, op="book", row=old)
    post(other, op="book", row=old)
    assert slot()["owner"] == "exampledonor@example.org"
    post(other, op="cancel", row=slot(), status=403)
    post(d, op="cancel", row=slot())
    assert slot()["status"] == "Open"
    post(other, op="book", row=slot())
    post(a, op="complete", row=slot())
    assert slot()["status"] == "Booked"
    monkeypatch.setattr("app.now", lambda: "2099-01-01T12:30")
    post(a, op="complete", row=slot())
    assert b"Completed" in other.get("/").data and not db.list("unit")
    post(a, op="toggle", row=db.get("user", slot()["owner"]))
    assert other.get("/").status_code == 302


def test_atomic_conflict(db):
    db.commit(record("unit", "XYZ"))
    stale = db.get("unit", "XYZ")
    db.commit(dict(stale, status="Issued"))
    with pytest.raises(Conflict):
        db.commit(record("request", "duplicate"), dict(stale, status="Discarded"))
    assert not db.get("request", "duplicate")
    assert db.get("unit", "XYZ")["status"] == "Issued"


def test_admin_bootstrap(db):
    app = create_app(db)
    runner = app.test_cli_runner()
    user = "staff@example.org"
    result = runner.invoke(args=["create-admin"], input=f"{user}\n{PW}\n{PW}\n")
    assert result.exit_code == 0, result.output
    assert db.get("user", user)["role"] == "admin"
    assert PW not in db.get("user", user)["password"]
