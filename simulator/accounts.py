"""限本機模擬器的帳號與工作階段。呼叫端持有每台模擬器的鎖。"""
import base64
import hashlib
import re
import secrets
import time

SERVICE = "/redfish/v1/AccountService"
ACCOUNTS = SERVICE + "/Accounts"
SESSIONS = "/redfish/v1/Local/Sessions"
ROLES = ("Administrator", "Operator", "ReadOnly")


def valid_password(value):
    return isinstance(value, str) and re.fullmatch(r"[ -~]{12,128}", value) and bool(value.strip())


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("ascii"), salt, 600000)


class Accounts:
    def __init__(self, docs, admin_password):
        self.managed = admin_password is not None
        self.rows = {}
        self.verifiers = {}
        self.sessions = {}
        self.version = 1
        self.next_id = 1
        docs["/redfish/v1/"]["AccountService"] = {"@odata.id": SERVICE}
        self.add("tester", "Administrator", admin_password or secrets.token_hex(20))

    def add(self, name, role, password):
        key = str(self.next_id)
        self.next_id += 1
        self.rows[key] = {"Id": key, "UserName": name, "RoleId": role, "Enabled": True,
                          "@odata.id": ACCOUNTS + "/" + key}
        self.set_password(key, password)
        return self.rows[key]

    def set_password(self, key, password):
        salt = secrets.token_bytes(16)
        self.verifiers[key] = salt, derive(password, salt)

    def authenticate(self, name, password):
        if not valid_password(password):
            return None
        for key, row in self.rows.items():
            if row["UserName"] == name and row["Enabled"]:
                salt, digest = self.verifiers[key]
                if secrets.compare_digest(digest, derive(password, salt)):
                    return key
        return None

    def actor(self, headers):
        auth = headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                name, password = base64.b64decode(auth[6:], validate=True).decode("ascii").split(":", 1)
            except ValueError:
                return None
            return self.authenticate(name, password)
        session = self.sessions.get(headers.get("X-Auth-Token"))
        if session and session[2] > time.monotonic():
            return session[0]
        return None

    def login(self, body):
        key = self.authenticate(body.get("UserName"), body.get("Password"))
        if not key:
            return 401, None, {}
        now = time.monotonic()
        self.sessions = {k:v for k,v in self.sessions.items() if v[2] > now}
        if len(self.sessions) >= 64:
            return 503, None, {}
        token = secrets.token_hex(24)
        path = SESSIONS + "/" + secrets.token_hex(8)
        self.sessions[token] = (key, path, now + 900)
        return 201, {}, {"Location":path, "X_Auth_Token":token}

    def handle(self, method, path, headers, body, actor):
        if path == SESSIONS and method == "POST":
            return self.login(body)
        if path.startswith(SESSIONS + "/"):
            token = headers.get("X-Auth-Token")
            session = self.sessions.get(token)
            if method == "DELETE" and session and path == session[1]:
                del self.sessions[token]
                return 204, None, {}
            return 404, None, {}
        if path == SERVICE and method == "GET":
            return 200, {"Accounts":{"@odata.id":ACCOUNTS}, "MinPasswordLength":12,
                         "MaxPasswordLength":128, "ServiceEnabled":True,
                         "Oem":{"Bmcmgr":{"Managed":self.managed, "Roles":ROLES}}}, {}
        collection = path == ACCOUNTS
        key = path.rsplit("/", 1)[-1]
        if not collection and (key not in self.rows or path != ACCOUNTS + "/" + key):
            return 404, None, {}
        tag = f'"accounts-{self.version}"'
        if method == "GET":
            data = ({"Members":[{"@odata.id":row["@odata.id"]} for row in self.rows.values()]}
                    if collection else self.rows[key])
            return 200, data, {"ETag":tag, "Allow":"GET, POST" if collection else "GET, PATCH, DELETE"}
        if not actor or not self.managed:
            return 401, None, {}
        if self.rows[actor]["RoleId"] != "Administrator":
            return 403, None, {}
        if headers.get("If-Match") != tag:
            return 412, None, {}
        if collection and method == "POST":
            name, role, password = body.get("UserName"), body.get("RoleId"), body.get("Password")
            if (set(body) != {"UserName","RoleId","Password"} or not isinstance(name, str)
                    or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", name)
                    or role not in ROLES or not valid_password(password)):
                return 400, None, {}
            if len(self.rows) >= 64 or any(r["UserName"] == name for r in self.rows.values()):
                return 409, None, {}
            row = self.add(name, role, password)
            self.version += 1
            return 201, {}, {"Location":row["@odata.id"]}
        if collection or method not in ("PATCH", "DELETE"):
            return 405, None, {}
        row = self.rows[key]
        removing = method == "DELETE" or body.get("Enabled") is False or (
            "RoleId" in body and body["RoleId"] != "Administrator")
        if removing and (actor == key or not any(r["Enabled"] and r["RoleId"] == "Administrator"
                                                 for i, r in self.rows.items() if i != key)):
            return 403, None, {}
        if method == "DELETE" and not body:
            del self.rows[key], self.verifiers[key]
        elif method == "PATCH" and set(body) == {"Password"} and valid_password(body["Password"]):
            self.set_password(key, body["Password"])
        elif method == "PATCH" and ((set(body) == {"Enabled"} and type(body["Enabled"]) is bool)
                                   or (set(body) == {"RoleId"} and body["RoleId"] in ROLES)):
            row.update(body)
        else:
            return 400, None, {}
        self.sessions = {k:v for k,v in self.sessions.items() if v[0] != key or k == headers.get("X-Auth-Token")}
        self.version += 1
        return 204, None, {}
