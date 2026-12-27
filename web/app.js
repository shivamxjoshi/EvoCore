const tree = document.querySelector("#skill-tree");
const statusMessage = document.querySelector("#status");
const filter = document.querySelector("#domain-filter");
const executePanel = document.querySelector("#execute-panel");
const executeDescription = document.querySelector("#execute-description");
const inputExample = document.querySelector("#input-example");
const abilityInput = document.querySelector("#ability-input");
const runButton = document.querySelector("#run-ability");
const runStatus = document.querySelector("#run-status");
const output = document.querySelector("#ability-output");
const browserErrors = document.querySelector("#browser-errors");
const browserErrorMessage = document.querySelector("#browser-error-message");
const autoHealLink = document.querySelector("#auto-heal-link");
let abilities = [];
let selectedAbility = null;
let pyodidePromise;

function reportBrowserError(error, source = "web/app.js", stack = "") {
  const message = error instanceof Error ? error.message : String(error);
  const details = [message, stack || (error instanceof Error ? error.stack : "")]
    .filter(Boolean)
    .join("\n");
  const issueBody = [
    "Browser-reported self-heal request.",
    "",
    `Error message: ${message}`,
    "",
    `Stack trace:\n${stack || (error instanceof Error ? error.stack : "Unavailable")}`,
    "",
    `Offending file: ${source || "web/app.js"}`,
    `Browser user-agent: ${navigator.userAgent}`,
  ].join("\n");
  const issueUrl = new URL("https://github.com/shivamxjoshi/EvoCore/issues/new");
  issueUrl.searchParams.set("labels", "self-heal");
  issueUrl.searchParams.set("title", `Browser error: ${message.slice(0, 100)}`);
  issueUrl.searchParams.set("body", issueBody);
  browserErrorMessage.textContent = details;
  autoHealLink.href = issueUrl.toString();
  browserErrors.hidden = false;
}

function healerTarget(source) {
  const path = String(source || "");
  const ability = path.match(/(?:^|\/)abilities\/([a-z][a-z0-9_]{0,59})\.py(?:$|[?#])/);
  if (ability) return `abilities/${ability[1]}.py`;
  return "web/app.js";
}

window.onerror = (message, source, line, column, error) => {
  reportBrowserError(
    error || new Error(String(message)),
    healerTarget(source),
    error?.stack || `${source || "web/app.js"}:${line || 0}:${column || 0}`,
  );
  return false;
};

window.onunhandledrejection = (event) => {
  reportBrowserError(event.reason || new Error("Unhandled promise rejection"));
};

function textElement(tag, value, className) {
  const element = document.createElement(tag);
  element.textContent = value || "";
  if (className) element.className = className;
  return element;
}

function render() {
  tree.replaceChildren();
  const selectedDomain = filter.value;
  const visible = abilities.filter((item) => selectedDomain === "all" || item.domain === selectedDomain);
  for (const ability of visible) {
    const card = document.createElement("article");
    card.className = "ability-card";
    const launch = document.createElement("button");
    launch.className = "ability-card-button";
    launch.type = "button";
    launch.setAttribute("aria-label", `Execute ${ability.name}`);
    const top = document.createElement("div");
    top.className = "card-top";
    top.append(textElement("h3", ability.name), textElement("span", ability.domain, "domain"));
    launch.append(top, textElement("p", ability.description));
    const proof = textElement("span", `✓ ${ability.test_status || "passed"}`, "verified");
    launch.append(proof);
    launch.addEventListener("click", () => selectAbility(ability));
    card.append(launch);
    card.append(
      textElement(
        "p",
        `Self-Uses: ${Number.isInteger(ability.self_uses) ? ability.self_uses : 0}`,
        "self-uses",
      ),
    );
    const source = document.createElement("div");
    source.className = "source";
    source.append(document.createTextNode("Inspired by "));
    const repo = ability.source_repo || "seed";
    if (/^[\w.-]+\/[\w.-]+$/.test(repo)) {
      const link = document.createElement("a");
      link.href = `https://github.com/${repo}`;
      link.textContent = repo;
      link.rel = "noopener noreferrer";
      source.append(link);
    } else {
      source.append(document.createTextNode(repo));
    }
    card.append(source);
    tree.append(card);
  }
  statusMessage.textContent = visible.length ? "" : "No verified abilities in this domain yet.";
}

function selectAbility(ability) {
  selectedAbility = ability;
  const example = ability.input_example && typeof ability.input_example === "object"
    ? ability.input_example
    : {};
  const exampleText = JSON.stringify(example, null, 2);
  executeDescription.textContent = ability.description || "";
  inputExample.textContent = exampleText;
  abilityInput.value = exampleText;
  runStatus.textContent = "";
  output.hidden = true;
  output.textContent = "";
  executePanel.hidden = false;
  executePanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function getPyodideRuntime() {
  if (!pyodidePromise) {
    if (typeof window.loadPyodide !== "function") {
      return Promise.reject(new Error("Pyodide script is unavailable."));
    }
    pyodidePromise = window.loadPyodide({
      indexURL: "https://cdn.jsdelivr.net/pyodide/v0.27.8/full/",
    }).catch((error) => {
      pyodidePromise = null;
      throw error;
    });
  }
  return pyodidePromise;
}

async function executeSelectedAbility() {
  if (!selectedAbility) return;
  runButton.disabled = true;
  output.hidden = true;
  runStatus.classList.remove("error");
  runStatus.textContent = "Loading Python runtime and ability…";
  try {
    const payload = JSON.parse(abilityInput.value);
    if (!payload || Array.isArray(payload) || typeof payload !== "object") {
      throw new Error("Input must be a JSON object.");
    }
    const response = await fetch(`./abilities/${encodeURIComponent(selectedAbility.name)}.py`);
    if (!response.ok) throw new Error(`Ability source returned ${response.status}`);
    const source = await response.text();
    const pyodide = await getPyodideRuntime();
    pyodide.setStderr({
      batched: (line) => reportBrowserError(new Error(line), "web/app.js"),
    });
    pyodide.globals.set("ability_source", source);
    pyodide.globals.set("payload_json", JSON.stringify(payload));
    try {
      const result = await pyodide.runPythonAsync(
        "import json\n" +
        "ability_namespace = {'__name__': 'browser_ability'}\n" +
        "exec(compile(ability_source, '<ability>', 'exec'), ability_namespace)\n" +
        "json.dumps(ability_namespace['run'](json.loads(payload_json)), ensure_ascii=False)"
      );
      output.textContent = JSON.stringify(JSON.parse(result), null, 2);
    } finally {
      pyodide.globals.delete("ability_source");
      pyodide.globals.delete("payload_json");
    }
    output.hidden = false;
    runStatus.textContent = "Ability completed.";
  } catch (error) {
    runStatus.textContent = error instanceof Error ? error.message : String(error);
    runStatus.classList.add("error");
    reportBrowserError(error, `abilities/${selectedAbility.name}.py`);
  } finally {
    runButton.disabled = false;
  }
}

async function loadEvolutionLog() {
  try {
    const [logResponse, registryResponse] = await Promise.all([
      fetch(`./evolution_log.json?t=${Date.now()}`, { cache: "no-store" }),
      fetch(`./abilities/registry.json?t=${Date.now()}`, { cache: "no-store" }),
    ]);
    if (!logResponse.ok) throw new Error(`Evolution log returned ${logResponse.status}`);
    if (!registryResponse.ok) throw new Error(`Ability registry returned ${registryResponse.status}`);
    const [log, registry] = await Promise.all([
      logResponse.json(),
      registryResponse.json(),
    ]);
    const logAbilities = new Map(
      (Array.isArray(log.abilities) ? log.abilities : []).map((ability) => [
        ability.name,
        ability,
      ]),
    );
    abilities = (Array.isArray(registry.abilities) ? registry.abilities : []).map(
      (ability) => ({ ...ability, ...logAbilities.get(ability.name) }),
    );
    document.querySelector("#generation").textContent = registry.generation ?? 0;
    document.querySelector("#total").textContent = abilities.length;
    document.querySelector("#last-evolution").textContent = log.last_evolution
      ? new Date(log.last_evolution).toLocaleString()
      : "Not yet";
    const domains = [...new Set(abilities.map((item) => item.domain).filter(Boolean))].sort();
    for (const domain of domains) {
      const option = document.createElement("option");
      option.value = domain;
      option.textContent = domain.replaceAll("_", " ");
      filter.append(option);
    }
    render();
  } catch (error) {
    statusMessage.textContent = `Unable to load evolution log: ${error.message}`;
  }
}

filter.addEventListener("change", render);
runButton.addEventListener("click", executeSelectedAbility);
document.querySelector("#close-execute").addEventListener("click", () => {
  executePanel.hidden = true;
  selectedAbility = null;
});
loadEvolutionLog();
