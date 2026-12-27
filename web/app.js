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
let abilities = [];
let selectedAbility = null;
let pyodidePromise;

const pyodideVersions = [
  {
    version: "0.27.8",
    scriptUrl: "https://cdn.jsdelivr.net/pyodide/v0.27.8/full/pyodide.js",
    indexUrl: "https://cdn.jsdelivr.net/pyodide/v0.27.8/full/",
  },
  {
    version: "0.26.4",
    scriptUrl: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js",
    indexUrl: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/",
  },
];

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

function loadPyodideVersion(runtime) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = runtime.scriptUrl;
    script.onload = async () => {
      try {
        if (typeof window.loadPyodide !== "function") {
          throw new Error(`Pyodide ${runtime.version} loaded without loadPyodide()`);
        }
        resolve(await window.loadPyodide({ indexURL: runtime.indexUrl }));
      } catch (error) {
        reject(error);
      }
    };
    script.onerror = (event) => {
      const detail = event.message || "script request failed";
      reject(new Error(`Pyodide ${runtime.version} script failed: ${detail} (${runtime.scriptUrl})`));
    };
    document.head.append(script);
  });
}

function loadPyodide() {
  if (!pyodidePromise) {
    const [primary, fallback] = pyodideVersions;
    const loading = loadPyodideVersion(primary).catch((primaryError) =>
      loadPyodideVersion(fallback).catch((fallbackError) => {
        throw new Error(
          `Pyodide ${primary.version} failed: ${primaryError.message}; ` +
          `Pyodide ${fallback.version} failed: ${fallbackError.message}`
        );
      })
    );
    pyodidePromise = loading.catch((error) => {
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
    const pyodide = await loadPyodide();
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
    runStatus.textContent = error.message;
    runStatus.classList.add("error");
  } finally {
    runButton.disabled = false;
  }
}

async function loadEvolutionLog() {
  try {
    const response = await fetch("./evolution_log.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`Evolution log returned ${response.status}`);
    const log = await response.json();
    abilities = Array.isArray(log.abilities) ? log.abilities : [];
    document.querySelector("#generation").textContent = log.generation ?? 0;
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
