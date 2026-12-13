const $ = (id) => document.getElementById(id);
let data,
  plan,
  rec,
  timer,
  busy = false;
function message(s) {
  $("error").textContent = s;
}
async function request(path, body, audio = false) {
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: {
            "X-Echo-Key": data.key,
            "Content-Type": audio
              ? "application/octet-stream"
              : "application/json",
          },
          body: audio ? body : JSON.stringify(body),
        }
      : {},
  );
  const j = await r.json();
  if (!r.ok)
    throw Error(
      typeof j.detail === "string"
        ? j.detail
        : "Niepoprawne dane. Odśwież stronę.",
    );
  return j;
}
function lock(on) {
  busy = on;
  for (let k of ["examples", "refresh", "list", "approval"]) $(k).inert = on;
  document.querySelector("form").inert = on;
  $("mic").disabled =
    on || !data?.voice || !navigator.mediaDevices || !window.MediaRecorder;
}
function reset() {
  if (plan)
    request("confirm", { token: plan.token, approve: false }).catch(() => {});
  plan = null;
  $("approval").hidden = $("result").hidden = true;
  message("");
}
function button(parent, label, fn) {
  let b = document.createElement("button");
  b.textContent = label;
  b.onclick = fn;
  $(parent).append(b);
  return b;
}
async function init() {
  reset();
  lock(true);
  try {
    data = await request("info");
    $("status").textContent = data.voice
      ? "●  Whisper lokalnie"
      : "●  Tryb tekstowy";
    $("folder").textContent = data.folder;
    $("llm").hidden = !data.model;
    $("examples").replaceChildren();
    $("list").replaceChildren();
    $("file").length = 1;
    for (let [id, label] of Object.entries(data.commands)) {
      let btn = button("examples", label, () => {
        reset();
        $("text").value = label;
        $("file").value = "";
        $("ai").checked = false;
        $("text").focus();
      });
      if (id === "code" && !data.code) {
        btn.disabled = true;
        btn.title = "Wymaga standardowej instalacji VS Code na Windowsie";
      }
    }
    for (let name of data.files) {
      $("file").add(new Option(name, name));
      button("list", name, () => {
        reset();
        $("file").value = name;
        $("ai").checked = false;
        $("text").value =
          data.commands[
            { xlsx: "excel", pdf: "pdf", csv: "today" }[
              name.split(".").pop().toLowerCase()
            ]
          ];
      });
    }
    $("state").textContent = data.voice
      ? "Kliknij mikrofon, aby nagrać do 15 sekund"
      : "Wpisz polecenie lub wybierz przykład";
  } catch (e) {
    message(e.message);
  } finally {
    lock(false);
  }
}
$("refresh").onclick = init;
for (let id of ["text", "file", "ai"]) $(id).oninput = reset;
document.querySelector("form").onsubmit = async (e) => {
  e.preventDefault();
  if (busy) return;
  reset();
  lock(true);
  try {
    plan = await request("plan", {
      text: $("text").value,
      name: $("file").value,
      ai: $("ai").checked,
    });
    $("action").textContent = plan.title;
    $("target").textContent =
      plan.name +
      (plan.kind === "today" ? " · " + plan.day : "") +
      (plan.ai
        ? " · Fragmenty PDF trafią do Ollama (" + data.model + ")"
        : "") +
      (plan.kind === "code" ? " · nowe okno bez rozszerzeń" : "") +
      "\nPlan jest ważny 2 minuty.";
    $("approval").hidden = false;
    $("approval").scrollIntoView({ block: "nearest" });
  } catch (e) {
    message(e.message);
  } finally {
    lock(false);
  }
};
$("no").onclick = () => {
  reset();
  message("Anulowano.");
};
$("yes").onclick = async () => {
  if (!plan || busy) return;
  const p = plan;
  plan = null;
  lock(true);
  $("approval").hidden = true;
  message("Wykonuję…");
  try {
    const r = await request("confirm", { token: p.token, approve: true });
    $("title").textContent = p.name;
    $("out").textContent = r.text;
    $("result").hidden = false;
    message("");
    $("result").scrollIntoView({ block: "nearest" });
  } catch (e) {
    message(e.message);
  } finally {
    lock(false);
  }
};
$("download").onclick = () => {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([$("title").textContent + "\n" + $("out").textContent], {
      type: "text/plain;charset=utf-8",
    }),
  );
  a.download = "echo-wynik.txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$("mic").onclick = async () => {
  if (rec?.state === "recording") {
    rec.stop();
    return;
  }
  if (busy) return;
  reset();
  lock(true);
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    let chunks = [];
    rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      clearTimeout(timer);
      stream.getTracks().forEach((t) => t.stop());
      $("mic").classList.remove("live");
      $("mic").disabled = true;
      $("state").textContent = "Rozpoznawanie na komputerze…";
      try {
        const ctx = new OfflineAudioContext(1, 16000, 16000);
        const audio = await ctx.decodeAudioData(
          await new Blob(chunks).arrayBuffer(),
        );
        const samples = audio.getChannelData(0);
        const pcm = Int16Array.from(samples, (v) =>
          Math.round(Math.min(1, Math.max(-1, v)) * 32767),
        );
        let j = await request("speech", pcm.buffer, true);
        $("text").value = j.text;
        $("state").textContent = "Sprawdź i popraw rozpoznany tekst.";
      } catch (e) {
        message(e.message);
        $("state").textContent = "Spróbuj ponownie lub wpisz tekst.";
      } finally {
        lock(false);
      }
    };
    rec.start();
    $("text").value = "";
    $("mic").disabled = false;
    $("mic").classList.add("live");
    $("state").textContent = "Nagrywam · kliknij ponownie, aby zakończyć";
    timer = setTimeout(() => {
      if (rec.state === "recording") rec.stop();
    }, 15000);
  } catch (e) {
    stream?.getTracks().forEach((t) => t.stop());
    message("Sprawdź zgodę na mikrofon lub użyj pola tekstowego.");
    lock(false);
  }
};
init();
