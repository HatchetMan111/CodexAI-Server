# 🧠 CodexAI-Server

Mit dem **lokalen Projektchat** arbeitest du im Browser mit der Codex-CLI auf deinem Rechner. Für Proxmox gibt es zusätzlich das dauerhafte Codex-Terminal im LXC und die optionale CloudCLI-Oberfläche.

![Projektchat auf dem Desktop](docs/preview.png)

## Welche Oberfläche öffne ich?

| Gewünschter Zugang | Start | Adresse im Browser |
|---|---|---|
| Projektchat auf dem eigenen Rechner | Python-Server wie unten starten | Vollständigen Startlink öffnen, standardmäßig Port 8093 |
| Originales Codex-Terminal im LXC | Proxmox-Basisinstallation | Web-Terminal-URL aus der Zusammenfassung, standardmäßig Port 8091 |
| Persönlicher Browserchat als Dienst im LXC | Basisinstallation mit `--lazyfish` oder später `--lazyfish-only` | Nach Aufbau des SSH-Tunnels `http://127.0.0.1:3210` öffnen |
| CloudCLI mit Datei-Explorer im LXC | Basisinstallation mit `--webui` | Web-UI-URL aus der Zusammenfassung, standardmäßig Port 8092 |

## Lokal starten

Du brauchst Linux oder macOS, Python 3.9 oder neuer und eine lauffähige Codex-CLI. Melde dich einmal im Terminal mit `codex login` an. Prüfe mit `codex login status`, ob die CLI deinen Zugang erkennt.

Im Checkout dieses Repos:

```bash
python3 app/chat/server.py --workspace .
```

Öffne den **vollständigen Startlink**, den der Server ausgibt. Er enthält einen privaten Zugangsschlüssel und bindet den Chat an `127.0.0.1:8093`. Der Schlüssel gilt bis zum nächsten Serverstart. Falls er im Browser fehlt, kannst du den Startlink in der Anmeldemaske einfügen. Beende den Server mit **Strg+C**.

- **Projekt wählen.** Ersetze den Punkt hinter `--workspace` durch deinen Projektpfad. Der Chat startet mit Lesezugriff. Für Aufgaben, bei denen Codex Dateien bearbeiten soll, starte ihn mit `python3 app/chat/server.py --workspace /pfad/zum/projekt --write`.
- **Chatten.** Enter sendet, Shift+Enter fügt eine Zeile ein. Pro Projekt läuft eine Anfrage gleichzeitig. **Stopp** beendet den laufenden CLI-Prozess. Bereits ausgeführte Dateiänderungen bleiben bestehen.
- **Fortsetzen.** Wähle einen Chat im Verlauf, um dessen Codex-Sitzung fortzusetzen. Browser und Server dürfen zwischendurch schließen. Bei einem Serverneustart brauchst du den neuen Startlink.
- **Daten.** Der Webserver speichert den Verlauf je Projekt in SQLite unter `${XDG_STATE_HOME:-~/.local/state}/codex-ai-chat/`. Die CLI verwaltet ihren eigenen Login und ihre Sitzungen. Bei der Nutzung von OpenAI verarbeitet der Dienst die Anfragen und den von der CLI eingebundenen Projektkontext. Die Oberfläche lädt Schriften, Skripte und Icons lokal.
- **Mobil und offline.** Der Verlauf ist auf kleinen Displays über das Menü erreichbar. Nach dem ersten Online-Aufruf kann der Browser die Oberfläche offline öffnen. Senden und Abrufen des Verlaufs benötigen den Server. Der Service Worker speichert ausschließlich die statischen Oberflächendateien. [Mobile Ansicht](docs/preview-mobile.png)
- **Anderer Port oder CLI-Pfad.** Nutze `--port 8100` bzw. `--codex /pfad/zu/codex`. In der Codex-Desktopumgebung verwendet der Server die bereitgestellte Runtime-CLI, sonst `codex` aus dem PATH.

### Den Projektchat auf einem anderen Rechner nutzen

Starte den Server im Projekt auf dem Zielrechner. Verbinde dich vom Browser-Rechner mit `ssh -N -L 8093:127.0.0.1:8093 benutzer@zielrechner` und öffne dort den vollständigen Startlink. Verwende auf beiden Seiten denselben Port. Der Server lauscht ausschließlich auf Loopback. Im LXC legt der aktualisierte Installer den Projektchat unter `/opt/codex-ai/chat/server.py` ab. Verwende einen Benutzer mit Zugriff auf das gewünschte Projekt und einem eigenen Codex-Login.

## ⚡ Installation (auf dem Proxmox-Host als root)

Wenn der Checkout auf dem Proxmox-Host liegt, verwendet der Installer die passenden App-Dateien direkt aus diesem Checkout:

```bash
bash install/codex-ai-server.sh
```

Prüfe auf dem Proxmox-Host mit `pvesm status --content rootdir`, ob der Zielstorage genug freien Platz hat. Die Basisinstallation benötigt standardmäßig 21 GiB freien Platz auf `local-lvm` (16 GiB RootFS und 5 GiB Reserve). Der Installer prüft den Platz vor der Containeranlage und auch vor einem Ersatz mit `--force`. Mit `--storage NAME --rootfs GIB` wählst du einen anderen Storage oder eine andere Größe.

Der folgende Einzeiler lädt den Installer von `main` und startet ihn erst nach erfolgreichem Download:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh
```

Das Script:

- wählt die nächste freie CT-ID (ab 200) und erstellt einen unprivilegierten
  LXC `codex-ai-server` (Debian 12, 2 vCPU, 4 GB RAM, 16 GB Disk, `onboot=1`,
  `nesting=1`)
- installiert die offizielle Codex-CLI als **packaged CLI** über den
  offiziellen Standalone-Installer (`chatgpt.com/codex/install.sh` – der
  verifiziert die Downloads selbst gegen `codex-package_SHA256SUMS` und
  legt das Paket-Layout unter `~/.codex/packages/standalone` an)
- installiert **ttyd 1.7.7** (statisch, SHA256SUMS-geprüft) als Web-Terminal
- richtet **systemd-Units** ein: `codex-ai-session.service` (tmux-Session
  `codex` mit Respawn-Wrapper) + `codex-ai-web.service` (ttyd auf 0.0.0.0:8091)
- verifiziert alles selbst (Services aktiv, `codex --version`, HTTP 200) und
  gibt URL + Zugangsdaten aus

### Optionen (hinter dem Skriptnamen anhängen)

| Option | Default | Bedeutung |
|---|---|---|
| `--id N` | nächste freie ab 200 | CT-ID |
| `--hostname NAME` | `codex-ai-server` | CT-Hostname (Identität für `--update`) |
| `--storage NAME` | `local-lvm` | Storage für rootfs |
| `--rootfs GB` | 16 | Disk-Größe |
| `--cores N` | 2 | vCPUs |
| `--memory MB` | 4096 | RAM |
| `--swap MB` | 512 | Swap |
| `--bridge BR` | `vmbr0` | Netzwerk-Bridge |
| `--ip CIDR` + `--gateway GW` | DHCP | statische IP |
| `--password PW` | automatisch | Root-Passwort des CT |
| `--port PORT` | 8091 | Web-Terminal-Port im CT |
| `--codex-version VER` | `latest` | feste Version z. B. `0.170.0`; `latest` = immer neuste |
| `--api-key KEY` | – | `OPENAI_API_KEY` + non-interaktiver Login |
| `--lazyfish` / `--lazyfish-only` | – | Lazyfish mitinstallieren bzw. im bestehenden CT nachrüsten |
| `--lazyfish-port PORT` | 3210 | Lokaler Port von Lazyfish im CT |
| `--webui` | – | zusätzlich die **CloudCLI-Web-UI** installieren (moderne Chat-Oberfläche für Codex, Port 8092, Node 22 wird mitgeliefert) |
| `--webui-port PORT` | 8092 | Port der Web-UI im CT |
| `--webui-only` | – | nur die Web-UI im bestehenden CT nachrüsten |
| `--force` | – | bestehenden CT löschen + neu anlegen (nächste freie ID) |
| `--yes / -y` | – | Rückfragen überspringen |
| `--update` / `--uninstall` / `--status` / `--debug` | – | Verwaltungsmodi |

---

## 🔑 Codex-Login (einmalig, nach der Installation)

Codex läuft direkt nach der Installation – der **Login** ist die einzige
Benutzer-Aufgabe. Öffne auf dem Proxmox-Host mit `pct enter CTID` eine Shell im neuen Container. Ersetze `CTID` durch die ausgegebene Nummer.

1. **Device-Code (empfohlen – kein lokaler Browser im CT nötig):**
   ```bash
   codex login --device-auth
   ```
   Codex zeigt eine **URL + einen Code**. URL von einem beliebigen Gerät
   (Desktop/Handy) öffnen, Code eingeben, mit dem ChatGPT-Konto anmelden.
   *(Device-Auth ist ein Beta-Feature – ggf. in den ChatGPT-Sicherheitseinstellungen
   einmal freischalten.)*

2. **OAuth wie am Desktop (via SSH-Tunnel):**
   ```bash
   ssh -L 1455:localhost:1455 root@<CT-IP>
   # in der SSH-Session:
   codex login
   ```
   Die OAuth-URL im lokalen Browser öffnen – der Callback (localhost:1455)
   läuft über den Tunnel zurück in den Container.

3. **API-Key (Abrechnung über OpenAI-Platform statt ChatGPT-Plan):**
   ```bash
   printenv OPENAI_API_KEY | codex login --with-api-key
   ```
   oder direkt beim Installer: `... " --api-key sk-...`

Status/Abmelden: `codex login status` / `codex logout`. Die Hilfe liegt auch
im Container: `/opt/codex-ai/LOGIN-HINWEISE`.

---

## 🖥️ Bedienung

- **Web-Terminal:** `http://<CT-IP>:8091` (Basic-Auth `codex` / generiertes
  Passwort aus der Install-Summary) → das originale Codex-TUI; die tmux-Session
  läuft weiter, auch wenn der Browser geschlossen wird.
- **Konsole:** `pct enter <CT-ID>` → `tmux attach -t codex`
- **Workspace:** `/root/codex-workspace` (im CT) – hier arbeitet Codex.
- Reboot-sicher: CT startet mit dem Host (`onboot=1`), systemd startet beide
  Units, der Respawn-Wrapper startet Codex neu, falls die Session beendet wird.

## 🖥️ Zusätzliche Web-UI: CloudCLI (claudecodeui)

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh --webui
```

Installiert zusätzlich zur ttyd-Terminal-UI die **CloudCLI-Web-UI**
([siteboon/claudecodeui](https://github.com/siteboon/claudecodeui) – React-Chat-Oberfläche,
Session-Verlauf, Datei-Explorer, mobil-tauglich) unter `http://<CT-IP>:8092`:

- läuft als eigener systemd-Service `codex-ai-ui.service` (Node 22 nach
  `/opt/node22`, SHA256-geprüft; npm-Paket `@cloudcli-ai/cloudcli`)
- nutzt **dieselbe Codex-Installation + denselben Login** wie das Terminal
  (`~/.codex/auth.json` – die UI nimmt die neuere System-Installation, nicht
  ihr gebündeltes Codex)
- **Beim ersten Öffnen ein Konto anlegen** (lokal gespeichert in
  `/opt/codex-ai/cloudcli/auth.db`), danach damit einloggen
- Im bestehenden CT nachrüsten: `... " --webui-only` · beim `--update` wird
  eine installierte Web-UI automatisch erkannt und aktualisiert

## Lazyfish mit der vorhandenen Codex-CLI nutzen

[Lazyfish (vitslam/codex-webui)](https://github.com/vitslam/codex-webui) stellt einen persönlichen Browser-Chat mit lokalem SQLite-Verlauf bereit. Lazyfish verwendet den Codex-Login in `/root/.codex` und öffnet neue Chats im vorhandenen Projektverzeichnis `/root/codex-workspace`. Weil der CodexAI-Server diese Dateien als root verwaltet, läuft auch Lazyfish als root **im unprivilegierten Container**. Der Web-Token gibt Zugriff auf diesen Benutzer und seine Projekte.

### Produktiv nutzen – Schritt für Schritt

1. Sichere den CodexAI-Container. Für einen konsistenten Wiederherstellungspunkt kannst du ein gestopptes CT-Backup verwenden. Ein Restore-Test sollte eine freie CT-ID und ein isoliertes Netzwerk verwenden.
2. **Bestehenden CodexAI-Server nachrüsten.** Auf dem Proxmox-Host als root ausführen. Der Installer erkennt einen einzelnen Container mit Hostnamen `codex-ai-server`. Bei einem abweichenden Namen hänge `--id CTID` mit der tatsächlichen Nummer an.

   ```bash
   curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh --lazyfish-only
   ```

   Für eine Neuinstallation des gesamten CodexAI-Servers verwende `--lazyfish`. Es gelten die Ressourcen des Basisinstallers (2 vCPU, 4096 MB RAM, 16 GB Disk). Lazyfish benötigt Python ab 3.11. Der Installer prüft den SHA-256-Wert des festgelegten Upstream-Archivs und aktiviert `codex-ai-lazyfish.service`.
3. **Web-Token abrufen.** Ersetze `CTID` in den folgenden Befehlen durch die Container-ID. Gib den Token nur im Anmeldefeld der Weboberfläche ein.

   ```bash
   pct exec CTID -- /opt/codex-ai/lazyfish/lazyfish token
   ```

4. **Im Browser öffnen.** Auf dem Rechner mit dem Browser einen SSH-Tunnel zum **Container** öffnen. Dafür brauchst du einen SSH-Benutzer mit Schlüsselzugang zum CT. Bei Bedarf erreichst du ihn über den Proxmox-Host mit der SSH-Option `-J benutzer@PVE-IP`.

   ```bash
   ssh -N -L 3210:127.0.0.1:3210 benutzer@CT-IP
   ```

   Öffne anschließend **http://127.0.0.1:3210** und melde dich mit dem Web-Token an. Lazyfish lauscht nur auf Loopback. Falls Port 3210 im CT belegt ist, wähle mit `--lazyfish-port 3211` einen freien Port und passe den Tunnel an. Falls der Codex-Login fehlt, bietet das Kontomenü die Geräteanmeldung an.
5. **Status und Update.** Im CT zeigt `/opt/codex-ai/lazyfish/lazyfish status` den laufenden Dienst an. `journalctl -u codex-ai-lazyfish -e` öffnet sein Journal. Mit dem Nachrüstbefehl kannst du nur Lazyfish erneut installieren. Der Host-Installer erkennt Lazyfish auch bei `--update`. Beende vorher laufende Aufträge. Ein erneuter Lauf übernimmt den bestehenden Token, Verlauf und Port. Konfiguration und Token liegen in `/root/.config/lazyfish`, Verlauf und Anhänge standardmäßig in `/root/.local/share/lazyfish`.
6. **Deaktivieren.** Mit `pct exec CTID -- systemctl disable --now codex-ai-lazyfish` schaltest du den Dienst bis zur nächsten Installation oder Aktualisierung aus. Um ihn dauerhaft aus automatischen Updates auszunehmen, entferne anschließend im CT die Datei `/etc/systemd/system/codex-ai-lazyfish.service` und führe `systemctl daemon-reload` aus. Konfiguration, Verlauf und Quellarchiv kannst du getrennt sichern. Die Option `--uninstall` des Basisinstallers löscht den gesamten CT.

### Rechtliches und Offline-Betrieb

Lazyfish 0.5.0a6 wird aus [Upstream-Commit 4beb2e9](https://github.com/vitslam/codex-webui/tree/4beb2e95480b5482cd24c15098d4292fce497b34) unter der MIT-Lizenz installiert. Lizenz und Dritthinweise liegen im entpackten Quellverzeichnis. Der Verlauf liegt im CT. Modellanfragen übertragen den benötigten Projektkontext an den konfigurierten Anbieter. Zum Lesen des Verlaufs muss der Browser den Dienst erreichen. Für neue Modellantworten braucht die CLI zusätzlich ihren Anbieter. Die installierte Upstream-Oberfläche hat keinen Offline-Service-Worker.

## 🔄 Update

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh --update
```

Installiert die (per `--codex-version` gewählte, Default `latest`) Version im
bestehenden CT neu. Login (`~/.codex`), `codex.env` und Workspace bleiben
erhalten; das Web-Terminal-Passwort wird vom CT übernommen.

## 🗑️ Deinstallation

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh --uninstall
```

Stoppt und löscht den CT inkl. Login-Daten und Workspace (`--uninstall --yes`
überspringt die Rückfrage).

## 🐞 Debugging

Bei Fehlern gibt das Script die **komplette Fehlerkette** aus (Zeile, Befehl,
Exit-Code, Log-Auszüge, Container-Logs) und behält den CT zur Inspektion.
Voller Trace:

```bash
curl -fsSL --retry 3 https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/main/install/codex-ai-server.sh -o /root/codex-ai-server.sh && bash /root/codex-ai-server.sh --debug
```

## ℹ️ Warum der Standalone-Installer?

Die nackte musl-Binary aus den GitHub-Releases
(`codex-x86_64-unknown-linux-musl.tar.gz`) ist **keine vollwertige
Installation** – die Codex-TUI startet einen Hintergrund-Daemon und braucht
das `codex-package`-Asset (mit `codex-code-mode-host`, `rg`, `bwrap` und
`codex-package.json`), sonst bricht sie mit
`Error: this CLI has no complete local package` ab (Live-Fund 2026-11-18).
Der offizielle Standalone-Installer baut exakt dieses Paket-Layout auf.

## ⚠️ Sicherheit

Das Web-Terminal ist ein **Root-Terminal im Container** und Codex ist ein
Agent mit Shell-Zugriff. Port 8091 **nicht** ohne VPN/Firewall ins Internet
exposen – die Basic-Auth ist kein Vollschutz.

## 🧪 Tests

**Live-Prüfung am 30.12.2026 auf Proxmox VE 9.1.1**

| Geprüfter Ablauf | Beobachtung |
|---|---|
| Speicherprüfung des veröffentlichten Installers (`5d79ae5`) | SHA-256 nach Download von `main` abgeglichen. Bei weniger als 9 GiB freiem Speicher stoppten beide Versuche mit `--rootfs 4` vor der Containeranlage (Exit 1). |
| Betrieb im vorhandenen unprivilegierten Debian-LXC | Das Installationsprotokoll belegt die Containeranlage und Codex CLI 0.180.0. Der veröffentlichte Befehl `--status` lieferte Exit 0. Das Web-Terminal antwortete ohne Passwort mit HTTP 401 und mit Passwort mit HTTP 200. |
| Update und Neustart des vorhandenen LXC | Das Hostprotokoll meldete ein abgeschlossenes Update. Proxmox protokollierte den Container-Neustart mit `OK`. Danach liefen Codex-Sitzung, Web-Terminal und Lazyfish. Die verwendete Installer-Version dieser Vorgänge ist im Protokoll nicht ausgewiesen. |
| Lazyfish im Browser | Die Token-Anmeldung funktionierte. Bei 320, 390 und 1440 Pixeln passte die Oberfläche ohne horizontales Scrollen. |
| Nativer Projektchat aus `main` | Im selben CT separat gestartet. Alle drei CLI-Protokolltests bestanden. Chromium prüfte Token-Zugriff (HTTP 401/200), Projektanzeige, drei Fensterbreiten und Offline-Neuladen. |

Im Container war kein Codex-Konto angemeldet. Für Modellantworten ist zusätzlich zur Web-Anmeldung der einmalige Codex-Login erforderlich. Eine vollständige **Neuinstallation des aktuellen Stands** mit anschließendem Update und Reboot auf einem eigenen Test-CT steht noch aus.

Lokal bestanden alle 25 Installer-Mocktests und alle 3 Projektchat-Tests.


```bash
PYTHONDONTWRITEBYTECODE=1 python3 tests/test_chat.py
```

Die Chat-Tests prüfen CLI-Aufruf, Folgefragen nach einem Neustart, Fehler, parallele Anfragen und Abbruch mit einer lokalen Test-CLI.


Mock-Harness ohne Proxmox-Host (alle `pct`/`curl`/`systemctl`/…-Aufrufe
gemockt):

```bash
tests/run-tests.sh
```

## Lizenz

MIT (siehe LICENSE). Die installierten Komponenten unterliegen eigenen
Lizenzen – Codex: Apache-2.0 (openai/codex), ttyd: MIT, CloudCLI-Web-UI:
AGPL-3.0 (siteboon/claudecodeui).
