EXPECTED = 200
DESCRIPTION = "Authenticate, update quota, and dispatch one in-process catalog request"


def prepare(app):
    code, _ = app.request({"action":"policy","tenant":"bench","key":"bench-local",
                           "route":"catalog","quota":100000})
    if code != 200:
        raise RuntimeError("Could not configure benchmark tenant")


def step(app, _i):
    return app.request({"action":"request","tenant":"bench","key":"bench-local"})[0]
