# NetPulse — Auto-Healing Cloud & Infrastructure Monitor

NetPulse adalah sistem pemantauan kesehatan server (infrastructure telemetry), HTTP uptime/latency probe, serta pemulihan layanan otomatis (auto-healing watchdog) berbasis Python (FastAPI) yang di-deploy di lingkungan Linux (Ubuntu WSL2) di belakang Nginx Reverse Proxy dan dikelola sebagai layanan latar belakang menggunakan systemd.

## Fitur Utama
- Real-Time Host Telemetry: Memantau beban CPU (vCPU), penggunaan memori (RAM), dan kapasitas penyimpanan disk secara langsung menggunakan psutil.
- Daemon & Service Health Check: Memeriksa status aktif layanan sistem Linux (nginx.service, cron.service) secara berkala.
- Auto-Healing Watchdog Engine: Tugas latar belakang asinkron yang memindai layanan setiap 5 detik dan otomatis menjalankan pemulihan (service start) ketika layanan terdeteksi mati (stopped), lengkap dengan pencatatan Incident Log dan dukungan notifikasi Discord Webhook.
- HTTP Uptime & Latency Probe: Mengukur waktu respons (latency dalam milidetik) dan kode status HTTP ke layanan lokal maupun portal eksternal.
- Production-Ready Deployment: Dijalankan sebagai daemon systemd (netpulse.service) di belakang Nginx Reverse Proxy.

## Arsitektur Sistem
Browser Client (Port 8080) -> Nginx Reverse Proxy -> Uvicorn ASGI Server (127.0.0.1:8000) -> FastAPI + Auto-Healing Watchdog -> Linux Kernel / Systemd Services

## Struktur Direktori
- main.py : Backend FastAPI, API metrik, & Auto-Healing Watchdog
- index.html : Dashboard NOC real-time (Tailwind CSS + Vanilla JS)
- requirements.txt : Daftar dependensi Python
- deploy/nginx-netpulse.conf : Konfigurasi Virtual Host & Reverse Proxy Nginx
- deploy/netpulse.service : Unit file systemd untuk background service

## Cara Menjalankan di Server Ubuntu
1. Clone repositori & siapkan Virtual Environment:
   git clone [https://github.com/FickoDaniarFP/netpulse-cloud-monitor.git](https://github.com/FickoDaniarFP/netpulse-cloud-monitor.git)
   cd netpulse-cloud-monitor
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
2. Jalankan server pengembangan:
   uvicorn main:app --host 0.0.0.0 --port 8000
3. Deployment Produksi (Nginx + Systemd):
   Salin file di dalam folder deploy/ ke /etc/nginx/sites-available/ dan /etc/systemd/system/, lalu aktifkan dengan systemctl enable --now netpulse.
