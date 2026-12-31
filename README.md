# 🧠 CodexAI-Server

**OpenAI Codex als dauerhaft laufende Session im Proxmox-LXC** – das originale
Codex-TUI, erreichbar im Netz über ein Web-Terminal (ttyd) im Browser.

Genau wie [ZCodeAI-Server](https://github.com/HatchetMan111/ZCodeAI-Server) und
[ClaudeCode-Proxmox](https://github.com/HatchetMan111/ClaudeCodeServerProxmox)
gebaute: ein Einzeiler, der einen unprivilegierten Debian-12-LXC erzeugt und
darin die **offizielle Codex-CLI** (Rust-Binary aus den
[openai/codex Releases](https://github.com/openai/codex/releases),
SHA-256-verifiziert, kein Node/npm nötig) als **systemd-Dauersession**
installiert.

---

## Lazyfish im LAN installieren

**Neuer Container:** Auf dem Proxmox-Host als root ausführen. Dieses kleine Profil verwendet den Storage `local` für die Containerdisk. Prüfe mit `pvesm status --content rootdir`, ob er dafür aktiviert ist und Platz für die 4-GiB-Disk sowie freie Kapazität für den laufenden Host hat. Das Profil eignet sich für einen ersten Chat. Für größere Projekte kannst du Disk und RAM erhöhen.

```bash
installer=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh -o "$installer" && bash "$installer" --lazyfish --lazyfish-lan --storage local --rootfs 4 --cores 1 --memory 1024 --swap 128
```

**Vorhandener CodexAI-Container:** Nutze stattdessen die [Nachrüstung](#lazyfish-mit-der-vorhandenen-codex-cli-nutzen). Nach der Installation öffnest du die ausgegebene LAN-Adresse `http://CT-IP:3210`. In der interaktiven Proxmox-Shell zeigt die abschließende Erfolgsmeldung die Webadresse und den Web-Token. Gib den Token im Anmeldefeld ein. Bei umgeleiteter Ausgabe erscheint der Abrufbefehl. Das Installationsprotokoll enthält den Web-Token nicht. Die persönliche Codex-Anmeldung erfolgt anschließend im Kontomenü. Nutze LAN-HTTP ausschließlich in einem vertrauten Netz.

## Web-Terminal ohne Lazyfish installieren

```bash
bash -c "$(wget -qLO - https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)"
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

### Optionen (hinter dem schließenden Anführungszeichen anhängen)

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
| `--webui` | – | zusätzlich die **CloudCLI-Web-UI** installieren (moderne Chat-Oberfläche für Codex, Port 8092, Node 22 wird mitgeliefert) |
| `--webui-port PORT` | 8092 | Port der Web-UI im CT |
| `--webui-only` | – | nur die Web-UI im bestehenden CT nachrüsten |
| `--force` | – | bestehenden CT löschen + neu anlegen (nächste freie ID) |
| `--yes / -y` | – | Rückfragen überspringen |
| `--update` / `--uninstall` / `--status` / `--debug` | – | Verwaltungsmodi |

---

## 🔑 Codex-Login (einmalig, nach der Installation)

Codex läuft direkt nach der Installation – der **Login** ist die einzige
Benutzer-Aufgabe (im Web-Terminal oder per `pct enter`):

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
bash -c "$(wget -qLO - https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)" --webui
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
  eine installierte Web-UI automatisch mitschaltet und aktualisiert

## Lazyfish mit der vorhandenen Codex-CLI nutzen

![Lazyfish im Browser nach der Web-Anmeldung](docs/lazyfish.png)

[Mobile Ansicht](docs/lazyfish-mobile.png)

[Lazyfish (vitslam/codex-webui)](https://github.com/vitslam/codex-webui) stellt einen persönlichen Browser-Chat mit lokalem SQLite-Verlauf bereit. Lazyfish verwendet den Codex-Login in `/root/.codex` und öffnet neue Chats im vorhandenen Projektverzeichnis `/root/codex-workspace`. Weil der CodexAI-Server diese Dateien als root verwaltet, läuft auch Lazyfish als root **im unprivilegierten Container**. Der Web-Token gibt Zugriff auf diesen Benutzer und seine Projekte.

### Produktiv nutzen – Schritt für Schritt

1. Sichere den CodexAI-Container. Für einen konsistenten Wiederherstellungspunkt kannst du ein gestopptes CT-Backup verwenden. Ein Restore-Test sollte eine freie CT-ID und ein isoliertes Netzwerk verwenden.
2. **Bestehenden CodexAI-Server nachrüsten.** Auf dem Proxmox-Host als root ausführen. Der Installer erkennt einen einzelnen Container mit Hostnamen `codex-ai-server`. Bei einem abweichenden Namen hänge `--id CTID` mit der tatsächlichen Nummer an.

   ```bash
   bash -c "$(curl -fsSL https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)" --lazyfish-only --lazyfish-lan
   ```

   Für einen neuen Container mit direktem Browserzugriff nutze den [LAN-Installationsbefehl](#lazyfish-im-lan-installieren). Ohne Ressourcenoptionen verwendet der Basisinstaller 2 vCPU, 4096 MB RAM und 16 GB Disk. Lazyfish benötigt Python ab 3.11. Der Installer prüft den SHA-256-Wert des festgelegten Upstream-Archivs und aktiviert `codex-ai-lazyfish.service`.
3. **Web-Token später erneut abrufen.** Ersetze `CTID` in den folgenden Befehlen durch die Container-ID. Gib den Token nur im Anmeldefeld der Weboberfläche ein.

   ```bash
   pct exec CTID -- /opt/codex-ai/lazyfish/lazyfish token
   ```

4. **Im Browser öffnen.** Der Befehl oben aktiviert den LAN-Zugriff. Öffne die vom Installer ausgegebene Adresse `http://CT-IP:3210` und melde dich mit dem Web-Token an. HTTP überträgt den Token unverschlüsselt. Verwende die LAN-Option nur in einem vertrauten Netz. Für Zugriff über einen SSH-Tunnel verwende beim Nachrüsten `--lazyfish-local`. Verbinde dich dann mit `ssh -N -L 3210:127.0.0.1:3210 benutzer@CT-IP` und öffne `http://127.0.0.1:3210`. Bei einem Portkonflikt kannst du `--lazyfish-port 3211` wählen. Wenn der Codex-Login fehlt, bietet das Kontomenü die Geräteanmeldung an.
5. **Status und Update.** Im CT zeigt `/opt/codex-ai/lazyfish/lazyfish status` den laufenden Dienst an. `journalctl -u codex-ai-lazyfish -e` öffnet sein Journal. Mit dem Nachrüstbefehl kannst du nur Lazyfish erneut installieren. Der Host-Installer erkennt Lazyfish auch bei `--update`. Beende vorher laufende Aufträge. Ein erneuter Lauf übernimmt den bestehenden Token, Verlauf und Port. Konfiguration und Token liegen in `/root/.config/lazyfish`, Verlauf und Anhänge standardmäßig in `/root/.local/share/lazyfish`.
6. **Deaktivieren.** Mit `pct exec CTID -- systemctl disable --now codex-ai-lazyfish` schaltest du den Dienst bis zur nächsten Installation oder Aktualisierung aus. Um ihn dauerhaft aus automatischen Updates auszunehmen, entferne anschließend im CT die Datei `/etc/systemd/system/codex-ai-lazyfish.service` und führe `systemctl daemon-reload` aus. Konfiguration, Verlauf und Quellarchiv kannst du getrennt sichern. Die Option `--uninstall` des Basisinstallers löscht den gesamten CT.

### Live-Test auf Proxmox VE

Am 30.12.2026 lief der [veröffentlichte Installationsbefehl](https://github.com/HatchetMan111/CodexAI-Server/tree/d3e1c0361e3e3082fa79b5cdfce32b38bc9c74e1#lazyfish-im-lan-installieren) auf Proxmox VE 9.1.1 mit Debian 12, 1 vCPU, 1024 MB RAM und einer 4-GiB-Disk auf Directory-Storage durch. CT 201 startete unprivilegiert mit Autostart. Installiert wurden Lazyfish 0.5.0a6 und Codex CLI 0.180.0.

| Prüfung | Ergebnis |
|---|---|
| Direkter LAN-Zugriff | Chromium erreichte die Container-IP auf Port 3210. Der Web-Token öffnete den Projektbereich. Ein Aufruf von `/api/status` ohne Anmeldung lieferte HTTP 401. |
| Desktop und Mobilgeräte | Der angemeldete Projektbereich passte bei 320, 390, 768 und 1440 Pixeln in die Fensterbreite. |
| Nachrüstung und Update | `--lazyfish-only --lazyfish-lan` und `--update` endeten mit Exit-Code 0. Die Prüfsummen von Token-Datei, Konfiguration, `codex.env` und einer Projektdatei blieben gleich. |
| Neustart | CT und Dienst starteten mit derselben IP. Die Browseranmeldung funktionierte erneut über das LAN. |
| Codex-Anbindung | Der Protokolltest mit `lazyfish doctor --probe` bestätigte die Verbindung zur installierten Codex-CLI. Eine Modellanfrage erfordert den persönlichen Codex-Login. |

### Rechtliches und Offline-Betrieb

Lazyfish 0.5.0a6 wird aus [Upstream-Commit 4beb2e9](https://github.com/vitslam/codex-webui/tree/4beb2e95480b5482cd24c15098d4292fce497b34) unter der MIT-Lizenz installiert. Lizenz und Dritthinweise liegen im entpackten Quellverzeichnis. Der Verlauf liegt im CT. Modellanfragen übertragen den benötigten Projektkontext an den konfigurierten Anbieter. Zum Lesen des Verlaufs muss der Browser den Dienst erreichen. Für neue Modellantworten braucht die CLI zusätzlich ihren Anbieter. Die installierte Upstream-Oberfläche hat keinen Offline-Service-Worker.

## 🔄 Update

```bash
bash -c "$(wget -qLO - https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)" --update
```

Installiert die (per `--codex-version` gewählte, Default `latest`) Version im
bestehenden CT neu. Login (`~/.codex`), `codex.env` und Workspace bleiben
erhalten; das Web-Terminal-Passwort wird vom CT übernommen.

## 🗑️ Deinstallation

```bash
bash -c "$(wget -qLO - https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)" --uninstall
```

Stoppt und löscht den CT inkl. Login-Daten und Workspace (`--uninstall --yes`
überspringt die Rückfrage).

## 🐞 Debugging

Bei Fehlern gibt das Script die **komplette Fehlerkette** aus (Zeile, Befehl,
Exit-Code, Log-Auszüge, Container-Logs) und behält den CT zur Inspektion.
Voller Trace:

```bash
bash -c "$(wget -qLO - https://raw.githubusercontent.com/HatchetMan111/CodexAI-Server/feature/lazyfish-webui/install/codex-ai-server.sh)" --debug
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

Mock-Harness ohne Proxmox-Host (alle `pct`/`curl`/`systemctl`/…-Aufrufe
gemockt):

```bash
tests/run-tests.sh
```

## Lizenz

MIT (siehe LICENSE). Die installierten Komponenten unterliegen eigenen
Lizenzen – Codex: Apache-2.0 (openai/codex), ttyd: MIT, CloudCLI-Web-UI:
AGPL-3.0 (siteboon/claudecodeui).
