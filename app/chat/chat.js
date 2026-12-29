"use strict";
const $ = id => document.getElementById(id);
const tokenKey = "codex-access";
if (location.hash.length > 1) {
  sessionStorage.setItem(tokenKey, location.hash.slice(1));
  history.replaceState(null, "", "/");
}
let chat = sessionStorage.getItem("codex-chat");
let active = null;
let working = false;
let ready = false;
let version = 0;
let timer;

async function api(action, data) {
  const response = await fetch("/api/" + action, {
    method: "POST",
    headers: {"Content-Type": "application/json", Authorization: "Bearer " + (sessionStorage.getItem(tokenKey) || "")},
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || "Serverfehler.");
    error.status = response.status;
    throw error;
  }
  return result;
}

function controls() {
  const canStop = Boolean(active && active === chat);
  $("stop").hidden = !canStop;
  $("stop").disabled = working;
  $("send").hidden = canStop;
  $("send").disabled = !ready || working || Boolean(active) || !$("prompt").value.trim();
}

function showMenu(open) {
  document.body.classList.toggle("menu", open);
  $("menu").setAttribute("aria-expanded", String(open));
}
function selectChat(id) {
  chat = id;
  if (id) sessionStorage.setItem("codex-chat", id);
  else sessionStorage.removeItem("codex-chat");
  showMenu(false);
  return refresh(true);
}
function displayMessages(messages) {
  const nodes = messages.filter(m => m.role !== "pending").map(message => {
    const article = document.createElement("article");
    article.className = "entry " + message.role;
    const label = document.createElement("b");
    label.textContent = {user:"Du", assistant:"Codex", error:"Hinweis"}[message.role];
    article.append(label);
    for (const [i, part] of message.body.split(/^`{3}[^\n]*$/gm).entries()) {
      if (i % 2 === 0) article.append(document.createTextNode(part.trim()));
      else {
        const pre = document.createElement("pre");
        pre.textContent = part.replace(/^\n|\n$/g, "");
        article.append(pre);
      }
    }
    return article;
  });
  $("messages").replaceChildren(...nodes);
}

async function refresh(forceScroll = false) {
  clearTimeout(timer);
  const request = ++version;
  try {
    const state = await api("state", {chat});
    if (request !== version) return;
    if (chat && !state.chats.some(c => c.id === chat)) return selectChat(null);
    ready = true;
    $("unlock").hidden = true;
    $("form").hidden = false;
    $("connection").textContent = "Lokaler Server";
    active = state.active;
    $("project").textContent = state.workspace;
    $("mode").textContent = state.mode === "read-only" ? "Nur lesen" : "Schreibzugriff";
    $("history").replaceChildren(...state.chats.map(c => {
      const button = document.createElement("button");
      button.textContent = c.title;
      button.title = c.title;
      button.setAttribute("aria-current", String(c.id === chat));
      button.onclick = () => selectChat(c.id);
      return button;
    }));
    $("intro").hidden = Boolean(chat);
    const scroll = $("scroll");
    const atBottom = scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 80;
    displayMessages(state.messages);
    if (forceScroll || atBottom) scroll.scrollTop = scroll.scrollHeight;
    $("notice").textContent = active ? (chat === active ? state.progress : "Codex arbeitet in einem anderen Chat.") : "";
  } catch (error) {
    if (request !== version) return;
    ready = false;
    $("connection").textContent = error.status === 401 ? "Anmeldung erforderlich" : "Verbindung unterbrochen";
    if (error.status === 401) {
      $("unlock").hidden = false;
      $("form").hidden = true;
    }
    $("notice").textContent = navigator.onLine ? error.message : "Offline. Die Verbindung zum lokalen Server fehlt.";
  } finally {
    if (request === version) {
      controls();
      timer = setTimeout(refresh, active || !ready ? 1200 : 8000);
    }
  }
}

$("unlock").onsubmit = event => {
  event.preventDefault();
  const value = $("access").value.trim();
  sessionStorage.setItem(tokenKey, value.includes("#") ? value.split("#").pop() : value);
  $("access").value = "";
  refresh();
};
$("menu").onclick = () => showMenu(!document.body.classList.contains("menu"));
document.addEventListener("keydown", event => { if (event.key === "Escape") showMenu(false); });
$("new").onclick = () => { selectChat(null); $("prompt").focus(); };
document.querySelectorAll("[data-prompt]").forEach(button => {
  button.onclick = () => { $("prompt").value = button.dataset.prompt; controls(); $("prompt").focus(); };
});
$("prompt").oninput = controls;
$("prompt").onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!$("send").disabled && !$("send").hidden) $("form").requestSubmit();
  }
};
$("form").onsubmit = async event => {
  event.preventDefault();
  if ($("send").disabled || active) return;
  working = true;
  controls();
  const prompt = $("prompt").value;
  try {
    const result = await api("send", {chat, prompt});
    if ($("prompt").value === prompt) $("prompt").value = "";
    await selectChat(result.chat);
  } catch (error) { $("notice").textContent = error.message; }
  finally { working = false; controls(); }
};
$("stop").onclick = async () => {
  working = true;
  controls();
  try { await api("stop", {chat}); await refresh(); }
  catch (error) { $("notice").textContent = error.message; }
  finally { working = false; controls(); }
};
window.addEventListener("online", () => refresh());
window.addEventListener("offline", () => refresh());
controls();
refresh();

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
