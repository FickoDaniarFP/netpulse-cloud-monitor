from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import asyncio
import psutil
import subprocess
import httpx
import time
import platform
from datetime import datetime

# Isi URL Discord Webhook jika ingin notif ke HP/PC (opsional, biarkan kosong jika tidak pakai)
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1579511222615941294/6fY76kO3gKhXGU7SvR6C0JmYud0w30gQc_r6zvVIsYGObIvXtoBBuBeFWGmJcPqAPPPx"

MONITORED_SERVICES = ["nginx", "cron"]
MONITORED_TARGETS = [
    {"name": "Web Server Lokal (Port 80)", "url": "http://127.0.0.1:80"},
    {"name": "NetPulse via Reverse Proxy (Port 8080)", "url": "http://127.0.0.1:8080"},
    {"name": "Portal PT Radnet Digital", "url": "https://radnet-digital.id"},
]

incident_logs = []

def check_service_status(service_name: str) -> str:
    try:
        result = subprocess.run(
            ["service", service_name, "status"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        return "RUNNING" if result.returncode == 0 else "STOPPED"
    except Exception:
        return "UNKNOWN"

def restart_service(service_name: str) -> bool:
    try:
        res = subprocess.run(
            ["sudo", "/usr/sbin/service", service_name, "start"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        return res.returncode == 0
    except Exception:
        return False

async def send_webhook_alert(message: str):
    if not DISCORD_WEBHOOK_URL:
        return
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(DISCORD_WEBHOOK_URL, json={"content": message})
    except Exception:
        pass

async def auto_healing_watchdog():
    while True:
        for svc in MONITORED_SERVICES:
            status = check_service_status(svc)
            if status == "STOPPED":
                now = datetime.now().strftime("%H:%M:%S")
                recovered = restart_service(svc)
                if recovered:
                    msg = f"[AUTO-HEALED] Layanan `{svc}.service` terdeteksi MATI pada {now} dan berhasil dinyalakan ulang otomatis."
                    incident_logs.insert(0, {
                        "time": now,
                        "service": f"{svc}.service",
                        "action": "RECOVERED",
                        "detail": "Service mati terdeteksi -> Berhasil restart otomatis"
                    })
                else:
                    msg = f"[CRITICAL] Layanan `{svc}.service` MATI pada {now} dan gagal dipulihkan otomatis!"
                    incident_logs.insert(0, {
                        "time": now,
                        "service": f"{svc}.service",
                        "action": "FAILED",
                        "detail": "Service mati -> Gagal melakukan auto-restart"
                    })
                # Simpan maksimal 15 log terbaru
                del incident_logs[15:]
                await send_webhook_alert(msg)
        await asyncio.sleep(5)

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(auto_healing_watchdog())
    yield
    task.cancel()

app = FastAPI(title="NetPulse - Auto-Healing NOC Monitor", lifespan=lifespan)

@app.get("/api/metrics")
async def get_system_metrics():
    cpu_percent = psutil.cpu_percent(interval=0.2)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    boot_time = datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S")

    services = {svc: check_service_status(svc) for svc in MONITORED_SERVICES}

    endpoints = []
    async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
        for target in MONITORED_TARGETS:
            start = time.perf_counter()
            try:
                resp = await client.get(target["url"])
                latency_ms = round((time.perf_counter() - start) * 1000, 1)
                endpoints.append({
                    "name": target["name"],
                    "url": target["url"],
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                    "healthy": resp.status_code < 400
                })
            except Exception as e:
                endpoints.append({
                    "name": target["name"],
                    "url": target["url"],
                    "status_code": "DOWN",
                    "latency_ms": None,
                    "healthy": False,
                    "error": str(e)
                })

    return {
        "hostname": platform.node(),
        "os": f"{platform.system()} {platform.release()}",
        "boot_time": boot_time,
        "cpu_percent": cpu_percent,
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_used_gb": round(memory.used / (1024 ** 3), 2),
        "ram_total_gb": round(memory.total / (1024 ** 3), 2),
        "ram_percent": memory.percent,
        "disk_used_gb": round(disk.used / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "services": services,
        "endpoints": endpoints,
        "incidents": incident_logs,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    }

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()
