# EdgeGate

A tenant policy console for experimenting with API authentication, quota enforcement, and routing. Each tenant has an integration, a key, and a per-minute limit. An authenticated request consumes quota in a fixed UTC minute window, then dispatches to the selected local integration.

Send a test request as `atlas` with `atlas-demo`. Next, try `sandbox` with `sandbox-demo` more than four times within one minute. The console tracks accepted, unauthorized, and rate-limited decisions. To try key rotation, save a policy for `sandbox` with a new key, then repeat a request using the old key.

Open [the captured dashboard](docs/run-preview.html) locally to view the dashboard with state recorded from an executed demo workflow. The preview is read-only.

![Live dashboard after a demo action](docs/dashboard.png)

## Run locally

Use Python 3.10 or newer. The dashboard uses HTML, CSS, and JavaScript. Python and SQLite handle the API and persistence. A fresh database loads sample data automatically.

```sh
python3 app.py --port 8080
```

Open [localhost:8080](http://127.0.0.1:8080). Use `--db path/to/demo.sqlite3` to run with a separate database.

## Architecture

```mermaid
flowchart LR
  UI["Tenant admin and test client"] --> API["Local JSON API"]
  API --> Policy["Auth and quota"]
  Policy --> DB[("Policies and counters")]
  Policy --> Route["In-process integrations"]
```

The gateway dispatches to canned in-process catalog and health integrations. The localhost admin is a trusted demo surface. A production version would need admin authentication, network upstreams, and distributed quota state.

## Test and benchmark

```sh
python3 -m unittest -v
python3 benchmark.py --requests 500 --workers 8
python3 benchmark.py --transport http --requests 500 --workers 8
```

The benchmark starts with a fresh temporary database and runs ten warmup iterations. An iteration measures this workload: authenticate, update quota, and dispatch one in-process catalog request. The default transport feeds HTTP bytes into the same handler the server uses. Choose `--transport http` to include loopback socket and server-thread overhead.

The recorded run completed 500 iterations with 8 workers at 3154.7 iterations/s and 4.182 ms p95. See [the raw run](docs/benchmark.json) for environment and status counts. These results cover the local simulation and depend on the machine and transport.
