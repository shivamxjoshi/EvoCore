const tree = document.querySelector("#skill-tree");
const statusMessage = document.querySelector("#status");
const filter = document.querySelector("#domain-filter");
let abilities = [];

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
    const top = document.createElement("div");
    top.className = "card-top";
    top.append(textElement("h3", ability.name), textElement("span", ability.domain, "domain"));
    card.append(top, textElement("p", ability.description));
    const proof = textElement("span", `✓ ${ability.test_status || "passed"}`, "verified");
    card.append(proof);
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
loadEvolutionLog();
