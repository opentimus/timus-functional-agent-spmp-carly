# Copyright 2027 Wuhan Haici Technology Co., Ltd. (武汉海辞科技有限公司)
# SPDX-License-Identifier: Apache-2.0
"""One loopback server per Carly workspace and connector identity."""
import json
import selectors
import socketserver
import threading
import time
import traceback
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

try:
    from vaultfs import activate as _vault_activate
    _vault_activate()
except ImportError:
    pass

from client import state_dir, MAX_REQUEST
from pages import Pages, PROJECT, DIRECTORY, SKILLS, stamp
from cache import TTL
from ext import overlays
from router import ROOT, registry
from build_cred import read_connector, ENV_FILE, MCP_FILE
from csp_relay import upstream_post
import config_page
import data_backend
import db_panel
import directory_policy
import sync_engine
import sync_widget
import build_page as build
from pack_lib import key_of_source, source_of

HOST = "127.0.0.1"
API_PREFIX = "api/internal/lowcode/normal/app/table/record/"
# The page pings every 4 minutes (see HEARTBEAT) so open tabs keep the local service alive;
# it exits only after a full idle day once every tab is closed, so stale tabs never hit Failed to fetch.
IDLE = 86400
HEARTBEAT = (b"<script>setInterval(function(){"
             b"fetch('./alive',{cache:'no-store'}).catch(function(){})"
             b"},240000)</script>")


def platform_payload(app, data):
    """Translate sys.* table/field keys from the front end into platform names; return (platform body, table key)."""
    table_key = str(data.get("tableName") or "")
    out = dict(data)
    out["tableName"] = source_of(app, table_key) or table_key
    record = dict(data.get("record") or {})

    def translate_list(items):
        if not isinstance(items, list):
            return items
        result = []
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                result.append({**item, "name": source_of(app, item["name"]) or item["name"]})
            else:
                result.append(item)
        return result

    for section in ("payloadFieldList", "queryFieldList"):
        if section in record:
            record[section] = translate_list(record[section])
    out["record"] = record
    return json.dumps(out, ensure_ascii=False).encode("utf-8"), table_key


def sys_payload(app, table_key, payload):
    """Translate payloadFieldList field names in a platform response back to sys.*."""
    try:
        doc = json.loads(payload.decode("utf-8"))
    except Exception:
        return payload

    def walk(node):
        if isinstance(node, dict):
            fields = node.get("payloadFieldList")
            if isinstance(fields, list):
                for item in fields:
                    if isinstance(item, dict) and isinstance(item.get("name"), str):
                        item["name"] = key_of_source(app, item["name"], table_key) or item["name"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(doc)
    return json.dumps(doc, ensure_ascii=False).encode("utf-8")


def settings_stamp():
    return tuple(stamp(p) if p.exists() else None for p in (ENV_FILE, MCP_FILE))


def code_files() -> tuple[Path, ...]:
    """Every file whose change has to restart the service, overlay included."""
    files = [*Path(ROOT, "runtime").glob("*.py"), *SKILLS.glob("*/scripts/*.py")]
    for folder in overlays():
        files.extend(folder.glob("*.py"))
        files.extend((folder / "panels").glob("*"))
    return tuple(sorted(set(files)))


def code_stamp():
    try:
        return tuple(stamp(path) for path in code_files())
    except FileNotFoundError:
        return None


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # A loopback-only listener needs no reverse DNS lookup.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def cacheable(result):
    status, payload = result
    if status != 200 or len(payload)>512*1024:
        return False
    try:
        data = json.loads(payload)
        rows = data.get("data", data)
        return (not data.get("errorCode") and data.get("success") is not False
                and isinstance(rows.get("rows"), list) and not rows.get("pageToken")
                and int(rows.get("total") or 0) <= len(rows["rows"]))
    except (ValueError, AttributeError, TypeError):
        return False


class Handler(BaseHTTPRequestHandler):
    # Reuse this thread and its upstream TLS connection for adjacent requests.
    protocol_version = "HTTP/1.1"
    timeout = 15

    def log_message(self, *args):
        pass

    def reply(self, status, data=b"", mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        # Always close local connections after a response: idle keep-alive sockets are
        # discarded by the server timeout, and a browser reusing a half-closed socket
        # after a long idle period would make buttons appear unresponsive.
        self.close_connection = True
        self.send_response(status)
        self.send_header("Connection", "close")
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'; connect-src 'self'; base-uri 'none'")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_error(self, error):
        """Log unexpected exceptions to the local service log for root-cause analysis."""
        try:
            log = Path(state_dir()) / "server.log"
            if log.exists() and log.stat().st_size > 512 * 1024:
                log.write_text("", encoding="utf-8")
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            with log.open("a", encoding="utf-8") as stream:
                stream.write("[{}] {}: {}\n".format(stamp, type(error).__name__, error))
                stream.write(traceback.format_exc())
        except OSError:
            pass

    def background(self, work):
        """Run connector work off the request thread; failures land in the service log."""
        def run():
            try:
                work()
            except Exception as error:
                self.log_error(error)
        threading.Thread(target=run, daemon=True).start()

    def sync_after_write(self, page):
        if not sync_engine.enabled(self.server.pages.pack):
            return

        def work():
            # A concurrent flush holds the queue lock; retry briefly so a burst of edits still drains.
            for _ in range(5):
                result = sync_engine.flush(self.server.pages.pack)
                if not result.get("busy"):
                    return
                time.sleep(3)

        self.background(work)

    def sync_on_entry(self, page):
        if not sync_engine.enabled(self.server.pages.pack):
            return
        tables = sorted(getattr(page, "tables", set()) or ())

        def work():
            if tables:
                sync_engine.pull(self.server.pages.pack, tables)
            # Anything the write trigger could not drain (lock contention, earlier failure) goes out now.
            sync_engine.flush(self.server.pages.pack)

        self.background(work)

    def locate(self):
        if self.headers.get("Host") != self.server.host:
            self.reply(403)
            return
        if settings_stamp() != self.server.settings:
            self.reply(409, {"errorMessage": "connection settings changed; reopen the page"})
            return
        try:
            found = self.server.pages.locate(urlsplit(self.path).path)
        except Exception:
            self.reply(503, {"errorMessage":"page configuration error; run diagnostics"})
            return
        if not found:
            self.reply(404)
        return found

    def redirect_go(self, query):
        """Single entry for left-nav links: create (or reuse) the session URL for a route key and redirect."""
        if self.headers.get("Host") != self.server.host:
            return self.reply(403)
        if settings_stamp() != self.server.settings:
            return self.reply(409, {"errorMessage": "connection settings changed; reopen the page"})
        params = parse_qs(query)
        route = (params.get("route") or [""])[0].strip()
        row = registry()[0].get(route)
        if not row or "view" not in row:
            return self.reply(404)
        try:
            path, _ = self.server.pages.launch({"route": route})
        except ValueError as error:
            return self.reply(400, {"errorMessage": str(error)})
        project = (params.get("project") or [""])[0].strip()
        if project and row.get("view") == "cascade":
            path += ("&" if "?" in path else "?") + urlencode({"project": project})
        self.close_connection = True
        self.send_response(302)
        self.send_header("Connection", "close")
        self.send_header("Location", "http://" + self.server.host + path)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'; connect-src 'self'; base-uri 'none'")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parts = urlsplit(self.path)
        if parts.path == "/go":
            return self.redirect_go(parts.query)
        found = self.locate()
        if not found:
            return
        page, suffix, session = found
        if not suffix:
            html = page.html
            stamp = sync_engine.pull_stamp(self.server.pages.pack)
            if isinstance(html, bytes):
                html = html.replace(b"</body>", HEARTBEAT + b"</body>", 1) if b"</body>" in html else html + HEARTBEAT
                html = html.replace(sync_widget.PULL_TOKEN.encode(), stamp.encode())
            else:
                html = html.replace("</body>", HEARTBEAT.decode() + "</body>", 1) if "</body>" in html else html + HEARTBEAT.decode()
                html = html.replace(sync_widget.PULL_TOKEN, stamp)
            self.sync_on_entry(page)
            return self.reply(200, html, "text/html")
        if suffix == "sync/status":
            try:
                return self.reply(200, sync_engine.status(self.server.pages.pack))
            except (data_backend.BackendError, config_page.PackError, ValueError) as error:
                return self.reply(400, {"errorMessage": str(error)})
        if suffix == "alive":
            return self.reply(200, {"ok": True})
        if page.view == "config" and suffix == "config/load":
            try:
                return self.reply(200, config_page.state())
            except (config_page.PackError, OSError) as error:
                return self.reply(400, {"errorMessage": str(error)})
        if page.view == "config" and suffix == "config/remote/token":
            try:
                return self.reply(200, config_page.remote_token())
            except (config_page.PackError, config_page.RemoteError, OSError) as error:
                return self.reply(400, {"errorMessage": str(error)})
        if page.view == "config" and suffix == "config/db/tables":
            if "database" not in config_page.capabilities():
                return self.reply(404, {"errorMessage": "not found"})
            try:
                return self.reply(200, db_panel.database_tables(config_page.PACK))
            except (data_backend.BackendError, config_page.PackError, ValueError) as error:
                return self.reply(400, {"errorMessage": str(error)})
            except OSError:
                return self.reply(500, {"errorMessage": "failed to read the local SQLite database"})
        if page.view == "config" and suffix == "config/db/rows":
            if "database" not in config_page.capabilities():
                return self.reply(404, {"errorMessage": "not found"})
            query = parse_qs(parts.query)

            def first(name, default=""):
                values = query.get(name) or []
                return values[0] if values else default

            table = first("table").strip()
            page_num = first("pageNum", "1").strip()
            page_size = first("pageSize", "50").strip()
            if not table:
                return self.reply(400, {"errorMessage": "table is required"})
            if not page_num.isdigit() or not page_size.isdigit():
                return self.reply(400, {"errorMessage": "pageNum and pageSize must be positive integers"})
            try:
                return self.reply(200, db_panel.database_rows(table, int(page_num), int(page_size), config_page.PACK))
            except (data_backend.BackendError, config_page.PackError, ValueError) as error:
                return self.reply(400, {"errorMessage": str(error)})
            except OSError:
                return self.reply(500, {"errorMessage": "failed to read the local SQLite database"})
        if suffix == "bootstrap" and page.view in PROJECT:
            try:
                payload = self.server.pages.bootstrap(page, session)
            except ValueError as error:
                return self.reply(400, {"errorMessage":str(error)})
            except RuntimeError as error:
                self.log_error(error)
                return self.reply(502, {"errorMessage":"failed to load project: " + str(error)})
            except Exception as error:
                self.log_error(error)
                return self.reply(500, {"errorMessage":"failed to load project: internal service error; check the service log or reopen the page"})
            return self.reply(200, payload)
        self.reply(404)

    def do_POST(self):
        if (self.headers.get("Origin") != "http://"+self.server.host
                or self.headers.get_content_type() != "application/json"):
            return self.reply(403)
        found = self.locate()
        if not found:
            return
        page, suffix, _ = found
        if suffix == "sync/flush":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if 0 < size <= 2**20:
                    self.rfile.read(size)
            except (TypeError, ValueError, OSError):
                pass
            return self.reply(200, sync_engine.flush(self.server.pages.pack))
        if suffix == "sync/drop":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2**20:
                    return self.reply(400)
                data = json.loads(self.rfile.read(size))
            except (TypeError, ValueError, OSError):
                return self.reply(400)
            revision_id = str((data or {}).get("revisionId") or "").strip()
            if not revision_id:
                return self.reply(400, {"errorMessage": "revisionId is required"})
            return self.reply(200, sync_engine.drop(self.server.pages.pack, revision_id))
        if page.view == "config":
            if suffix not in ("config/save", "config/sync", "config/push",
                              "config/remote", "config/remote/test", "config/init"):
                return self.reply(404)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2**20:
                    return self.reply(400)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    return self.reply(400, {"errorMessage": "invalid request format"})
                if suffix == "config/init":
                    with self.server.write_lock:
                        result = config_page.initialize(data.get("version"))
                    if not result.get("ok"):
                        message = str(result.get("error") or "initialization failed")
                        if result.get("stage") == "remote":
                            raise config_page.RemoteError(message)
                        raise config_page.PackError(message)
                    self.server.pages.queries.invalidate()
                elif suffix == "config/sync":
                    result = config_page.sync(data.get("version"), str(data.get("app") or ""))
                elif suffix == "config/push":
                    result = sync_engine.flush(self.server.pages.pack)
                elif suffix == "config/remote":
                    result = config_page.remote_save(str(data.get("base_url") or ""),
                                                     str(data.get("token") or ""))
                elif suffix == "config/remote/test":
                    result = config_page.remote_test()
                else:
                    with self.server.write_lock:
                        result = config_page.save(data.get("config"), data.get("version"))
            except config_page.ConflictError as error:
                return self.reply(409, {"errorMessage": str(error)})
            except config_page.RemoteError as error:
                return self.reply(502, {"errorMessage": str(error) or "remote sync failed"})
            except (config_page.PackError, ValueError, TypeError, KeyError) as error:
                return self.reply(400, {"errorMessage": str(error) or "configuration validation failed"})
            except OSError:
                return self.reply(500, {"errorMessage": "failed to save configuration; check file permissions and retry"})
            return self.reply(200, result)
        if not suffix.startswith(API_PREFIX):
            return self.reply(404)
        op = suffix[len(API_PREFIX):]
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2**20:
                return self.reply(400)
            body = self.rfile.read(size)
            data = json.loads(body)
            if not page.allowed(op, data):
                return self.reply(403, {"errorMessage":"this page has no permission for that action"})
        except directory_policy.DirectoryError as err:
            return self.reply(403, {"errorMessage":str(err)})
        except (TypeError, AttributeError, KeyError, ValueError):
            return self.reply(400)
        guarded = page.view in DIRECTORY and op != "page"
        sqlite_mode = True
        needs_lock = guarded or (sqlite_mode and op != "page")
        with self.server.write_lock if needs_lock else nullcontext():
            if guarded:
                try:
                    directory_policy.validate(page.view, op, data["record"], page.directory)
                except directory_policy.DirectoryError as err:
                    return self.reply(409, {"errorMessage":str(err)})
                except Exception:
                    return self.reply(409, {"errorMessage":"directory validation failed; changes not submitted, refresh and verify"})
            if sqlite_mode:
                query = urlsplit(self.path).query
                try:
                    result = data_backend.sqlite_request(self.server.pages.pack, op, data, query)
                except data_backend.BackendError as err:
                    return self.reply(err.status, {"errorMessage": str(err)})
                except Exception as err:
                    self.log_error(err)
                    return self.reply(500, {"errorMessage": "local SQLite store error; check the data file and retry"})
                if op != "page":
                    self.sync_after_write(page)
                return self.reply(200, result)
            target = suffix[3:]
            query = urlsplit(self.path).query
            if query:
                target += "?" + query
            headers = {"Authorization":"Bearer "+self.server.token, "Content-Type":"application/json",
                       "Accept":"application/json"}
            app = self.server.pages.pack["apps"][build.APP]
            platform_body, table_key = platform_payload(app, data)
            def forward():
                status, payload, _ = upstream_post(target, platform_body, headers, retry=op=="page")
                return status, sys_payload(app, table_key, payload)

            cache = self.server.pages.queries
            try:
                if op == "page":
                    ttl = TTL.get(data["tableName"], 0)
                    if page.view in DIRECTORY or page.view in ("receivable", "payment", "pricing", "analytics"):
                        ttl = 0
                    if "pageToken=" in query or len(body) > 65536:
                        ttl = 0
                    result = cache.get((target, body), ttl, forward, cacheable)
                else:
                    cache.invalidate()
                    try:
                        result = forward()
                    finally:
                        cache.invalidate(delay=3)
            except Exception:
                return self.reply(502, {"errorMessage":"gateway connection interrupted"})
            self.reply(*result)


class Control(socketserver.StreamRequestHandler):
    timeout = 5

    def handle(self):
        service = self.server.web
        try:
            req = json.loads(self.rfile.readline(MAX_REQUEST+1))
            stale = service.settings != settings_stamp() or service.code != code_stamp()
            if req.get("status"):
                pages = service.pages
                result = {"running":True, "cached_pages":len(pages.cached),
                          "page_hits":pages.hits, "page_misses":pages.misses,
                          "query_hits":pages.queries.hits, "query_misses":pages.queries.misses,
                          "stale":stale}
            elif stale:
                service.retire = True
                self.server.server_close()
                result = {"stale":True}
            else:
                started = time.perf_counter()
                path, hit = service.pages.launch(req)
                result = {"url":"http://"+service.host+path,
                          "timing":{"page_hit":hit, "prepare_ms":round((time.perf_counter()-started)*1000,2)}}
        except ValueError as e:
            result = {"error":str(e)}
        except Exception:
            result = {"error":"page initialization failed; run python3 runtime/doctor.py"}
        self.wfile.write(json.dumps(result).encode()+b"\n")


def queue_watchdog(web, interval: float = 10.0) -> None:
    """Drain queued revisions even when no write or page entry reached the trigger (lock contention, retries)."""
    while not getattr(web, "retire", False):
        time.sleep(interval)
        try:
            pack = web.pages.pack
            if not sync_engine.enabled(pack):
                continue
            if sync_engine.queue(pack)["counts"].get("pending"):
                sync_engine.flush(pack)
        except Exception:
            continue


def main():
    registry()
    token = ""
    try:
        config = read_connector()
        token = str(config.get("token") or "")
    except (Exception, SystemExit):
        # No connector installed: local pages still work, only remote sync stays unavailable.
        token = ""
    addr = Path(state_dir()) / "ctl"
    addr.unlink(missing_ok=True)
    with LocalServer((HOST,0), Handler) as web, socketserver.UnixStreamServer(str(addr),Control) as ctrl:
        ctrl.web = web
        web.host = f"{HOST}:{web.server_port}"
        web.code = code_stamp()
        web.settings = settings_stamp()
        web.token = token
        web.pages = Pages()
        web.write_lock = threading.Lock()
        web.retire = False
        threading.Thread(target=queue_watchdog, args=(web,), daemon=True).start()
        identity = addr.stat().st_ino
        try:
            with selectors.DefaultSelector() as poll:
                for srv in (web, ctrl):
                    poll.register(srv, selectors.EVENT_READ)
                print("ready", flush=True)
                while not web.retire:
                    events = poll.select(IDLE)
                    if not events:
                        break
                    for event, _ in events:
                        event.fileobj._handle_request_noblock()
        finally:
            if addr.exists() and addr.stat().st_ino == identity:
                addr.unlink()


if __name__ == "__main__":
    main()
