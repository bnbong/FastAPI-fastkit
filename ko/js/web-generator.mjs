// Web generator page: renders the form from the precomputed model at once and
// lets a module worker (web-generator-worker.mjs) run fastkit in Pyodide.
// Every visible text comes from web-generator-strings/<lang>.json or from the
// model (catalog text). User and catalog text is only ever set as text.
//
// The page loads this module with a plain <script type="module">. If
// Material's "navigation.instant" feature is enabled one day, mount() must be
// called again on each page change (Material's document$ observable).

import { splitExtraPackages } from "./web-generator-core.mjs";

const LANGUAGES = ["en", "ko", "ja", "zh", "es", "fr", "de"];
const FORM_SCHEMA = 1;
const CHECK_DELAY_MS = 200;
const NONE = "None";
// A valid starting name, so the file list and command show up at once.
const DEFAULT_NAME = "my-fastapi-app";
const STAGE_KEYS = { runtime: "loading_runtime", packages: "loading_packages", fastkit: "loading_fastkit" };
const NAME_PROBLEMS = { empty: "name_empty", characters: "name_characters", digit: "name_digit", keyword: "name_keyword", dependency: "name_dependency" };
// Python's keyword.kwlist: only for instant feedback before Python is ready;
// the Python check replaces these results once it runs.
const PYTHON_KEYWORDS = new Set(("False None True and as assert async await break class continue def del elif "
  + "else except finally for from global if import in is lambda nonlocal not or pass raise return try while "
  + "with yield").split(" "));

// ------------------------------------------------------------------
// Small DOM helpers
// ------------------------------------------------------------------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (name === "className") node.className = value;
    else if (name === "text") node.textContent = value;
    else if (name === "hidden") node.hidden = Boolean(value);
    else if (value === true) node.setAttribute(name, "");
    else node.setAttribute(name, String(value));
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function isHttpsURL(value) {
  try {
    return new URL(value).protocol === "https:";
  } catch {
    return false;
  }
}

// Renders "Run `uv sync`" style catalog text: backtick spans become <code>.
function inlineText(text) {
  const parts = String(text).split("`");
  return parts.map((part, index) => (index % 2 === 1 ? el("code", { text: part }) : document.createTextNode(part)));
}

async function fetchJSON(url) {
  // Revalidate: the model and strings change with each docs deploy.
  const response = await fetch(url, { credentials: "same-origin", cache: "no-cache" });
  if (!response.ok) {
    const error = new Error(response.status + " " + url);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function pageLanguage() {
  const lang = (document.documentElement.lang || "en").toLowerCase().split("-")[0];
  return LANGUAGES.includes(lang) ? lang : "en";
}

function siteRoot(mount) {
  const config = document.getElementById("__config");
  if (config) {
    try {
      const base = JSON.parse(config.textContent).base;
      if (typeof base === "string") return new URL(base.replace(/\/?$/, "/"), document.baseURI);
    } catch {
      // fall through to the data attribute
    }
  }
  if (mount.dataset.fkgAssets) return new URL(mount.dataset.fkgAssets.replace(/\/?$/, "/"), document.baseURI);
  return new URL("../../", document.baseURI);
}

function prefersWindows() {
  const platform = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || "";
  return /win/i.test(platform);
}

function supportsGenerator() {
  return typeof WebAssembly === "object" && typeof BigInt64Array === "function" && typeof Worker === "function";
}

// ------------------------------------------------------------------
// The generator UI
// ------------------------------------------------------------------

class Generator {
  constructor(mount, { lang, strings, model, assetsURL }) {
    this.mount = mount;
    this.lang = lang;
    this.strings = strings;
    this.model = model;
    this.assetsURL = assetsURL;
    this.phase = "starting"; // starting | ready | failed
    this.busy = null; // null | "checking" | "generating"
    this.touched = new Set();
    this.lastCheck = null;
    this.problems = [];
    this.checkSeq = 0;
    this.requests = new Map();
    this.nextId = 1;
    this.checkTimer = null;
    this.download = null; // { url, filename }
    this.windows = prefersWindows();
    this.lastMeta = null;
    this.manifest = null;
    this.fields = {};
  }

  t(key, params = {}) {
    const text = this.strings[key] !== undefined ? this.strings[key] : key;
    return text.replace(/\{(\w+)\}/g, (match, name) => (params[name] !== undefined ? String(params[name]) : match));
  }

  // ---------------------------------------------------------------- model

  level(id = this.fields.level ? this.currentLevel() : this.model.defaults.level) {
    return this.model.levels.find((level) => level.id === id) || this.model.levels[0];
  }

  currentLevel() {
    const checked = this.mount.querySelector('input[name="fkg-level"]:checked');
    return checked ? checked.value : this.model.defaults.level;
  }

  currentDatabase() {
    const level = this.level();
    if (!level.asks_database) return null;
    return this.fields.database.value || level.default_database;
  }

  isSQL(databaseId) {
    const database = this.model.databases.find((item) => item.id === databaseId);
    return Boolean(database && database.sql);
  }

  defaultsFor(levelId, databaseId) {
    const byLevel = (this.model.defaults_by || {})[levelId] || {};
    return byLevel[databaseId] || byLevel[this.level(levelId).default_database] || {};
  }

  // ---------------------------------------------------------------- render

  render() {
    clear(this.mount);
    this.mount.classList.add("fkg-mounted");

    this.status = el("div", { className: "fkg-status", role: "status", "aria-live": "polite" });
    this.statusText = el("span", { className: "fkg-status-text" });
    this.statusNote = el("span", { className: "fkg-status-note" });
    this.status.append(el("span", { className: "fkg-spinner", "aria-hidden": "true" }), this.statusText, this.statusNote);
    this.alert = el("div", { className: "fkg-alert", role: "alert" });

    const form = el("form", { className: "fkg-form", novalidate: true, "aria-label": this.t("generate") });
    form.addEventListener("submit", (event) => event.preventDefault());

    const main = el("div", { className: "fkg-main" });
    main.append(this.renderName(), this.renderLevels(), this.renderDatabase(), this.renderCustomise());
    const side = el("div", { className: "fkg-side" });
    side.append(this.renderPreview(), this.renderCommand(), this.renderGenerate());
    form.append(el("div", { className: "fkg-layout" }, main, side));

    this.result = el("section", { className: "fkg-result", hidden: true, "aria-labelledby": "fkg-result-heading" });
    this.footer = el("p", { className: "fkg-footer" });

    this.mount.append(this.status, this.alert, form, this.result, this.footer);
    this.form = form;
    form.addEventListener("input", (event) => this.onInput(event));
    form.addEventListener("change", (event) => this.onInput(event));

    this.applyLevel();
    this.renderFooter();
  }

  field(id, labelKey, control, helpText) {
    const help = helpText ? el("p", { className: "fkg-help", id: id + "-help" }, helpText) : null;
    const error = el("p", { className: "fkg-error", id: id + "-error", hidden: true });
    const describedBy = [help ? id + "-help" : null].filter(Boolean).join(" ");
    if (describedBy) control.setAttribute("aria-describedby", describedBy);
    control.id = id;
    return el("div", { className: "fkg-field" }, el("label", { for: id, text: this.t(labelKey) }), control, help, error);
  }

  renderName() {
    const input = el("input", {
      type: "text",
      name: "project_name",
      required: true,
      autocomplete: "off",
      spellcheck: "false",
      autocapitalize: "off",
      maxlength: String(this.limit("project_name", 64)),
    });
    input.dataset.field = "project_name";
    input.value = DEFAULT_NAME;
    this.fields.project_name = input;
    return this.field("fkg-project-name", "field_name", input, this.t("field_name_help"));
  }

  limit(field, fallback) {
    const limits = this.model.limits || {};
    return Number.isFinite(limits[field]) ? limits[field] : fallback;
  }

  renderLevels() {
    const fieldset = el("fieldset", { className: "fkg-levels", "aria-describedby": "fkg-level-help" });
    fieldset.append(el("legend", { text: this.t("field_level") }));
    fieldset.append(el("p", { className: "fkg-help", id: "fkg-level-help", text: this.t("field_level_help") }));
    const cards = el("div", { className: "fkg-cards" });
    this.model.levels.forEach((level, index) => {
      const id = "fkg-level-" + level.id;
      const input = el("input", {
        type: "radio",
        name: "fkg-level",
        id,
        value: level.id,
        "aria-describedby": id + "-desc",
      });
      input.checked = level.id === this.model.defaults.level;
      input.dataset.field = "level";
      const card = el(
        "label",
        { className: "fkg-card", for: id },
        input,
        el("span", { className: "fkg-card-step", "aria-hidden": "true", text: String(index + 1) }),
        el("span", { className: "fkg-card-body" },
          el("span", { className: "fkg-card-title", text: level.label }),
          el("span", { className: "fkg-card-desc", id: id + "-desc", text: level.description })),
      );
      cards.append(card);
    });
    fieldset.append(cards);
    this.fields.level = fieldset;
    return fieldset;
  }

  renderDatabase() {
    const select = el("select", { name: "database" });
    select.dataset.field = "database";
    for (const database of this.model.databases) {
      select.append(el("option", { value: database.id, text: database.label || database.id }));
    }
    this.fields.database = select;
    this.databaseSummary = el("span");
    const wrapper = this.field("fkg-database", "field_database", select, this.databaseSummary);
    this.databaseField = wrapper;
    return wrapper;
  }

  renderCustomise() {
    const details = el("details", { className: "fkg-customise" });
    details.append(el("summary", { text: this.t("customise_summary") }));
    details.append(el("p", { className: "fkg-help", text: this.t("customise_help") }));
    details.addEventListener("toggle", () => this.scheduleCheck());
    this.fields.customise = details;

    this.featuresSet = el("fieldset", { className: "fkg-group" }, el("legend", { text: this.t("features_legend") }));
    this.deploymentSet = el("fieldset", { className: "fkg-group" }, el("legend", { text: this.t("deployment_legend") }));
    this.axisControls = {};
    for (const axis of this.model.axes || []) {
      if (axis.id === "database") continue;
      const target = axis.id === "deployment" ? this.deploymentSet : this.featuresSet;
      target.append(axis.multi ? this.renderMultiAxis(axis) : this.renderSingleAxis(axis));
    }

    const project = el("fieldset", { className: "fkg-group" }, el("legend", { text: this.t("project_legend") }));
    const pm = el("select", { name: "package_manager" });
    pm.dataset.field = "package_manager";
    for (const manager of this.model.package_managers || []) {
      pm.append(el("option", { value: manager.id, text: manager.id }));
    }
    pm.value = this.model.defaults.package_manager;
    this.fields.package_manager = pm;
    this.pmSummary = el("span");
    project.append(this.field("fkg-package-manager", "field_package_manager", pm, this.pmSummary));

    const text = (name, key, attrs = {}) => {
      const input = el("input", { type: "text", name, autocomplete: "off", ...attrs });
      input.dataset.field = name;
      this.fields[name] = input;
      return input;
    };
    project.append(this.field("fkg-author", "field_author",
      text("author", "field_author", { autocomplete: "name", maxlength: String(this.limit("author", 200)) })));
    project.append(this.field("fkg-author-email", "field_author_email",
      text("author_email", "field_author_email", { type: "email", autocomplete: "email", spellcheck: "false",
        maxlength: String(this.limit("author_email", 254)) })));
    const description = el("textarea", { name: "description", rows: "2",
      maxlength: String(this.limit("description", 500)) });
    description.dataset.field = "description";
    this.fields.description = description;
    project.append(this.field("fkg-description", "field_description", description));
    project.append(this.field("fkg-extra-packages", "field_extra_packages",
      text("extra_packages", "field_extra_packages", { spellcheck: "false", autocapitalize: "off" }),
      this.t("extra_packages_help")));

    // Rule feedback sits right under the feature choices it is about.
    details.append(this.featuresSet, this.deploymentSet, this.renderRules(), project);
    return details;
  }

  renderSingleAxis(axis) {
    const id = "fkg-axis-" + axis.id;
    const select = el("select", { name: "axis-" + axis.id });
    select.dataset.axis = axis.id;
    const options = (axis.options || []).filter((option) => option.id !== NONE);
    for (const option of options) select.append(el("option", { value: option.id, text: option.label || option.id }));
    select.append(el("option", { value: axis.none || NONE, text: axis.none_label || axis.none || NONE }));
    const summary = el("span", { className: "fkg-help-line fkg-summary" });
    const hint = el("span", { className: "fkg-hint", hidden: true });
    const help = el("span", {}, axis.description ? el("span", { className: "fkg-help-line", text: axis.description }) : null,
      summary, hint);
    const wrapper = el("div", { className: "fkg-field" },
      el("label", { for: id, text: axis.label }), select,
      el("p", { className: "fkg-help", id: id + "-help" }, help),
      el("p", { className: "fkg-error", id: id + "-error", hidden: true }));
    select.id = id;
    select.setAttribute("aria-describedby", id + "-help");
    this.axisControls[axis.id] = { axis, select, summary, hint, wrapper };
    return wrapper;
  }

  renderMultiAxis(axis) {
    const id = "fkg-axis-" + axis.id;
    const set = el("fieldset", { className: "fkg-multi", "aria-describedby": axis.description ? id + "-help" : null });
    set.append(el("legend", { text: axis.label }));
    if (axis.description) set.append(el("p", { className: "fkg-help", id: id + "-help", text: axis.description }));
    const boxes = [];
    for (const option of (axis.options || []).filter((item) => item.id !== NONE)) {
      const boxId = id + "-" + option.id.replace(/[^A-Za-z0-9_-]/g, "_");
      const box = el("input", { type: "checkbox", id: boxId, value: option.id,
        "aria-describedby": option.summary ? boxId + "-desc" : null });
      box.dataset.axis = axis.id;
      boxes.push(box);
      set.append(el("div", { className: "fkg-check" }, box,
        el("label", { for: boxId },
          el("span", { className: "fkg-check-title", text: option.label || option.id }),
          option.summary ? el("span", { className: "fkg-check-desc", id: boxId + "-desc", text: option.summary }) : null)));
    }
    set.append(el("p", { className: "fkg-error", id: id + "-error", hidden: true }));
    this.axisControls[axis.id] = { axis, boxes, wrapper: set };
    return set;
  }

  renderRules() {
    this.rules = el("div", { className: "fkg-rules", hidden: true });
    return this.rules;
  }

  renderPreview() {
    this.previewCount = el("p", { className: "fkg-count", text: this.t("preview_waiting") });
    this.previewTree = el("div", { className: "fkg-tree" });
    this.preview = el("section", { className: "fkg-panel fkg-preview", "aria-labelledby": "fkg-preview-heading" },
      el("h2", { id: "fkg-preview-heading", text: this.t("preview_heading") }), this.previewCount, this.previewTree);
    return this.preview;
  }

  renderCommand() {
    this.commandCode = el("code", { id: "fkg-command-code" });
    this.commandPre = el("pre", { className: "fkg-command", hidden: true }, this.commandCode);
    this.copyButton = el("button", { type: "button", className: "md-button fkg-copy", hidden: true, text: this.t("copy") });
    this.copyButton.addEventListener("click", () => this.copyCommand());
    this.copyStatus = el("span", { className: "fkg-copy-status", role: "status" });
    this.identityNote = el("p", { className: "fkg-help", hidden: true, text: this.t("git_identity_note") });
    this.shellNote = el("p", { className: "fkg-help", hidden: true, text: this.t("windows_shell_note") });
    this.commandWaiting = el("p", { className: "fkg-count", text: this.t("preview_waiting") });
    this.commandToggle = this.renderOsToggle("command");
    this.commandToggle.hidden = true;
    this.command = el("section", { className: "fkg-panel", "aria-labelledby": "fkg-command-heading" },
      el("h2", { id: "fkg-command-heading", text: this.t("command_heading") }),
      this.commandWaiting, this.commandToggle, this.commandPre, this.shellNote,
      el("div", { className: "fkg-row" }, this.copyButton, this.copyStatus), this.identityNote);
    return this.command;
  }

  renderGenerate() {
    this.generateButton = el("button", {
      type: "button",
      className: "md-button md-button--primary fkg-generate",
      "aria-describedby": "fkg-generate-why",
    }, el("span", { className: "fkg-spinner fkg-button-spinner", "aria-hidden": "true" }),
    el("span", { className: "fkg-generate-label", text: this.t("generate") }));
    this.generateButton.addEventListener("click", () => this.generate());
    this.generateWhy = el("p", { className: "fkg-help", id: "fkg-generate-why" });
    this.privacy = el("p", { className: "fkg-help fkg-privacy", text: this.t("intro_privacy") });
    return el("div", { className: "fkg-actions" }, this.generateButton, this.generateWhy, this.privacy);
  }

  renderFooter() {
    clear(this.footer);
    const notice = el("a", { href: this.assetsURL + "NOTICE.txt", text: this.t("runs_on_pyodide") });
    if (this.manifest && this.manifest.fastkit_version) {
      const commit = (this.manifest.commit || "").slice(0, 12);
      this.footer.append(this.t("version_note", { version: this.manifest.fastkit_version, commit: commit || "-" }), " · ");
    }
    this.footer.append(notice);
  }

  // ---------------------------------------------------------------- level-dependent parts

  applyLevel() {
    const level = this.level();
    this.databaseField.hidden = !level.asks_database;
    if (level.asks_database && !this.databaseTouched) this.fields.database.value = level.default_database;
    this.featuresSet.hidden = !level.has_features;
    this.deploymentSet.hidden = !level.has_features || !this.axisControls.deployment;
    this.showSelection(this.lastCheck && this.lastCheck.selection);
    this.updateSummaries();
  }

  // Shows untouched axes at the level's defaults (or at the effective
  // selection of the last check, which adds implied options).
  showSelection(selection) {
    const level = this.level();
    if (!level.has_features) return;
    const defaults = this.defaultsFor(level.id, this.currentDatabase());
    for (const [axisId, control] of Object.entries(this.axisControls)) {
      const fromCheck = selection && selection[axisId] !== undefined ? selection[axisId] : undefined;
      if (this.touched.has(axisId) && fromCheck === undefined) continue;
      const value = fromCheck !== undefined ? fromCheck : defaults[axisId];
      if (control.select) {
        control.select.value = value === null || value === undefined || value === "" ? NONE : String(value);
        if (control.select.selectedIndex < 0) control.select.value = NONE;
      } else {
        const values = new Set(Array.isArray(value) ? value : value && value !== NONE ? [value] : []);
        for (const box of control.boxes) box.checked = values.has(box.value);
      }
    }
  }

  updateSummaries() {
    const database = this.model.databases.find((item) => item.id === this.fields.database.value);
    this.databaseSummary.textContent = database && database.summary ? database.summary : "";
    const manager = (this.model.package_managers || []).find((item) => item.id === this.fields.package_manager.value);
    this.pmSummary.textContent = manager && manager.description ? manager.description : "";
    const sql = this.isSQL(this.currentDatabase());
    for (const control of Object.values(this.axisControls)) {
      if (!control.select) continue;
      const option = (control.axis.options || []).find((item) => item.id === control.select.value);
      control.summary.textContent = option && option.summary ? option.summary : "";
      const needsSQL = control.axis.options && control.axis.options.some((item) => item.id === "Alembic");
      control.hint.hidden = !(needsSQL && control.select.value === "Alembic" && !sql);
      control.hint.textContent = this.t("alembic_needs_sql");
    }
  }

  // ---------------------------------------------------------------- form state

  onInput(event) {
    const target = event.target;
    if (target.dataset.os) return; // display choice only, not part of the form
    if (target.dataset.axis) this.touched.add(target.dataset.axis);
    if (target.dataset.field === "database") this.databaseTouched = true;
    if (target.dataset.field === "level") {
      this.databaseTouched = false;
      this.touched.clear();
      this.lastCheck = null;
      this.applyLevel();
    } else if (target.dataset.field === "database") {
      this.lastCheck = null;
      this.showSelection(null);
      this.updateSummaries();
    } else {
      this.updateSummaries();
    }
    this.scheduleCheck(event.type === "change" ? 0 : CHECK_DELAY_MS);
  }

  axisValue(control) {
    if (control.select) return control.select.value;
    return control.boxes.filter((box) => box.checked).map((box) => box.value);
  }

  formData() {
    const level = this.level();
    const customise = this.fields.customise.open;
    const form = {
      schema: FORM_SCHEMA,
      project_name: this.fields.project_name.value,
      level: level.id,
      database: level.asks_database ? this.fields.database.value : null,
      customise,
      features: {},
      package_manager: this.model.defaults.package_manager,
      author: "",
      author_email: "",
      description: "",
      extra_packages: [],
    };
    if (!customise) return form;
    if (level.has_features) {
      for (const axisId of this.touched) {
        const control = this.axisControls[axisId];
        if (control) form.features[axisId] = this.axisValue(control);
      }
    }
    form.package_manager = this.fields.package_manager.value;
    form.author = this.fields.author.value;
    form.author_email = this.fields.author_email.value;
    form.description = this.fields.description.value;
    form.extra_packages = splitExtraPackages(this.fields.extra_packages.value);
    return form;
  }

  // Instant checks while Python loads; same rules as the Python side.
  localProblems(form) {
    const problems = [];
    const name = form.project_name;
    const nameMax = this.limit("project_name", 64);
    if (!name) problems.push({ field: "project_name", code: "empty", params: {} });
    else if (!/^[\p{L}\p{N}]+$/u.test(name.replace(/[_-]/g, ""))) problems.push({ field: "project_name", code: "characters", params: {} });
    else if (/^\p{Nd}/u.test(name)) problems.push({ field: "project_name", code: "digit", params: {} });
    else if (PYTHON_KEYWORDS.has(name)) problems.push({ field: "project_name", code: "keyword", params: { name } });
    else if (name.length > nameMax) problems.push({ field: "project_name", code: "too_long", params: { max: String(nameMax) } });
    return problems;
  }

  problemText(problem) {
    const params = problem.params || {};
    const field = problem.field;
    if (field === "project_name" && NAME_PROBLEMS[problem.code]) {
      return this.t(NAME_PROBLEMS[problem.code], { name: params.name !== undefined ? params.name : this.fields.project_name.value });
    }
    if (problem.code === "too_long") {
      return this.t("too_long", { max: params.max !== undefined ? params.max : this.limit(field, "") });
    }
    if (problem.code === "too_many") {
      return this.t("too_many_packages", { max: params.max !== undefined ? params.max : this.limit(field, "") });
    }
    if (problem.code === "email") return this.t("email_invalid");
    if (problem.code === "package") {
      return this.t("extra_package_invalid", { package: params.package !== undefined ? params.package : params.value || "" });
    }
    return this.t("invalid_value");
  }

  controlFor(problem) {
    const field = problem.field;
    if (field === "features") {
      const control = this.axisControls[(problem.params || {}).axis];
      return control ? control.select || control.wrapper : null;
    }
    if (field === "customise") return null;
    return this.fields[field] || null;
  }

  showProblems(problems) {
    this.problems = problems;
    for (const node of this.form.querySelectorAll(".fkg-error")) {
      node.hidden = true;
      node.textContent = "";
    }
    for (const node of this.form.querySelectorAll("[aria-invalid]")) {
      node.removeAttribute("aria-invalid");
      const describedBy = (node.getAttribute("aria-describedby") || "").split(" ").filter((id) => id && !id.endsWith("-error"));
      if (describedBy.length) node.setAttribute("aria-describedby", describedBy.join(" "));
      else node.removeAttribute("aria-describedby");
    }
    const unplaced = [];
    for (const problem of problems) {
      const control = this.controlFor(problem);
      const errorNode = control ? this.errorNodeFor(control) : null;
      if (!errorNode) {
        unplaced.push(problem);
        continue;
      }
      errorNode.hidden = false;
      if (errorNode.textContent) errorNode.append(el("br"));
      errorNode.append(this.problemText(problem));
      control.setAttribute("aria-invalid", "true");
      const describedBy = new Set((control.getAttribute("aria-describedby") || "").split(" ").filter(Boolean));
      describedBy.add(errorNode.id);
      control.setAttribute("aria-describedby", Array.from(describedBy).join(" "));
    }
    return unplaced;
  }

  errorNodeFor(control) {
    const wrapper = control.closest(".fkg-field, .fkg-multi, fieldset");
    if (!wrapper) return null;
    const nodes = wrapper.querySelectorAll(":scope > .fkg-error");
    return nodes.length ? nodes[nodes.length - 1] : null;
  }

  // ---------------------------------------------------------------- checks

  scheduleCheck(delay = CHECK_DELAY_MS) {
    clearTimeout(this.checkTimer);
    // Any edit invalidates a check still in flight.
    this.checkSeq += 1;
    const form = this.formData();
    const local = this.localProblems(form);
    if (this.phase !== "ready") {
      this.showProblems(local);
      this.updateGenerate();
      return;
    }
    if (local.length) {
      // Python would say the same; skip the round trip.
      this.applyCheck({ ok: false, problems: local, rule_errors: [], notes: [], files: [] }, form);
      return;
    }
    this.busy = this.busy === "generating" ? this.busy : "checking";
    this.mount.classList.add("fkg-checking");
    this.updateGenerate();
    this.checkTimer = setTimeout(() => this.runCheck(), delay);
  }

  async runCheck() {
    const seq = this.checkSeq;
    const form = this.formData();
    const sent = JSON.stringify(form);
    // A result applies only if nothing changed since the request was sent.
    const current = () => seq === this.checkSeq && this.phase === "ready" && JSON.stringify(this.formData()) === sent;
    try {
      const result = await this.request("check", form);
      if (!current()) return;
      this.applyCheck(result, form);
    } catch (error) {
      if (!current()) return;
      this.applyCheck({ ok: false, problems: error.problems || [], rule_errors: [], notes: [], files: [] }, form);
      if (!error.problems) this.showFailure("generation", error);
    }
  }

  applyCheck(result, form) {
    if (this.busy === "checking") this.busy = null;
    this.mount.classList.remove("fkg-checking");
    const unplaced = this.showProblems(result.problems || []);
    this.lastCheck = result.ok ? result : this.lastCheck && { ...this.lastCheck, stale: true };
    this.lastResult = result;
    if (result.selection) this.showSelection(result.selection);
    this.updateSummaries();
    this.renderRuleFeedback(result, unplaced);
    if (result.ok) {
      this.renderTree(result.files || []);
      this.renderCommandText(result);
      this.announce(this.t("preview_count", { count: (result.files || []).length }));
    }
    this.preview.classList.toggle("fkg-stale", !result.ok);
    this.command.classList.toggle("fkg-stale", !result.ok);
    this.lastForm = form;
    this.updateGenerate();
  }

  renderRuleFeedback(result, unplaced) {
    clear(this.rules);
    const errors = (result.rule_errors || []).slice();
    for (const problem of unplaced) errors.push(this.problemText(problem));
    const notes = result.notes || [];
    if (errors.length) {
      this.rules.append(el("div", { className: "fkg-box fkg-box-error" },
        el("p", { className: "fkg-box-title" }, el("span", { className: "fkg-icon", "aria-hidden": "true", text: "✕" }),
          this.t("rule_errors_heading")),
        el("ul", {}, errors.map((text) => el("li", {}, inlineText(text))))));
    }
    if (notes.length) {
      this.rules.append(el("div", { className: "fkg-box fkg-box-note" },
        el("p", { className: "fkg-box-title" }, el("span", { className: "fkg-icon", "aria-hidden": "true", text: "i" }),
          this.t("notes_heading")),
        el("ul", {}, notes.map((text) => el("li", {}, inlineText(text))))));
    }
    this.rules.hidden = !errors.length && !notes.length;
  }

  renderTree(paths) {
    clear(this.previewTree);
    this.previewCount.textContent = this.t("preview_count", { count: paths.length });
    const root = { dirs: new Map(), files: [] };
    for (const path of paths) {
      const parts = path.split("/");
      let node = root;
      for (const part of parts.slice(0, -1)) {
        if (!node.dirs.has(part)) node.dirs.set(part, { dirs: new Map(), files: [] });
        node = node.dirs.get(part);
      }
      node.files.push(parts[parts.length - 1]);
    }
    const build = (node, depth) => {
      const list = el("ul", depth === 0 ? { className: "fkg-tree-root" } : {});
      for (const name of Array.from(node.dirs.keys()).sort()) {
        const details = el("details", depth === 0 ? { open: true } : {},
          el("summary", {}, el("span", { className: "fkg-dir", text: name + "/" })),
          build(node.dirs.get(name), depth + 1));
        list.append(el("li", {}, details));
      }
      for (const name of node.files.slice().sort()) {
        const item = el("li", {}, el("span", { className: "fkg-file", text: name }));
        if (name.endsWith(".sh")) item.append(" ", el("span", { className: "fkg-badge", text: this.t("executable") }));
        list.append(item);
      }
      return list;
    };
    this.previewTree.append(build(root, 0));
  }

  renderCommandText(result) {
    this.commandResult = result;
    this.commandWaiting.hidden = true;
    this.commandToggle.hidden = false;
    this.commandPre.hidden = false;
    this.copyButton.hidden = false;
    this.showCommand();
    this.identityNote.hidden = !result.identity_note;
  }

  // The command box shows the bash/zsh line or, with the Windows toggle, the
  // PowerShell line; the copy button copies what is shown.
  showCommand() {
    const result = this.commandResult;
    if (!result) return;
    const windows = this.windows && result.command_text_windows;
    this.commandCode.textContent = (windows ? result.command_text_windows : result.command_text) || "";
    this.shellNote.hidden = !windows;
  }

  async copyCommand() {
    const text = this.commandCode.textContent;
    try {
      await navigator.clipboard.writeText(text);
      this.copyStatus.textContent = this.t("copied");
    } catch {
      const range = document.createRange();
      range.selectNodeContents(this.commandCode);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      this.copyStatus.textContent = this.t("copy_manual");
    }
    clearTimeout(this.copyTimer);
    this.copyTimer = setTimeout(() => { this.copyStatus.textContent = ""; }, 4000);
  }

  // ---------------------------------------------------------------- generate button

  blockedReason() {
    if (this.busy === "generating") return "generating";
    if (this.phase !== "ready") return this.phase === "failed" ? "failed" : "wait";
    if (this.problems.length) return "fix";
    if (this.lastResult && !this.lastResult.ok) return (this.lastResult.rule_errors || []).length ? "rules" : "fix";
    if (this.busy === "checking" || !this.lastResult || !this.checkedCurrentForm()) return "checking";
    return null;
  }

  // True when the last applied check was for exactly the form on screen.
  checkedCurrentForm() {
    return Boolean(this.lastForm) && JSON.stringify(this.lastForm) === JSON.stringify(this.formData());
  }

  updateGenerate() {
    const reason = this.blockedReason();
    const button = this.generateButton;
    if (reason) button.setAttribute("aria-disabled", "true");
    else button.removeAttribute("aria-disabled");
    button.classList.toggle("fkg-busy", reason === "generating");
    button.querySelector(".fkg-generate-label").textContent = this.t(reason === "generating" ? "generating" : "generate");
    const why = { wait: "generate_wait", fix: "generate_fix", rules: "rule_errors_heading" }[reason];
    this.generateWhy.textContent = why ? this.t(why) : "";
    this.generateWhy.hidden = !why;
  }

  async generate() {
    const reason = this.blockedReason();
    if (reason === "checking") {
      // A check is pending: run it now and continue if it passes for the
      // form as it is now.
      clearTimeout(this.checkTimer);
      await this.runCheck();
      if (this.blockedReason()) return this.focusFirstProblem();
    } else if (reason) {
      if (reason === "fix" || reason === "rules") this.focusFirstProblem();
      return;
    }
    // Build exactly the form the last check accepted.
    const form = this.lastForm;
    this.busy = "generating";
    this.clearAlert();
    this.updateGenerate();
    this.announce(this.t("generating"));
    try {
      const { zip, meta } = await this.request("build", form);
      this.busy = null;
      this.offerDownload(zip, meta);
      this.renderResult(meta);
      this.updateGenerate();
    } catch (error) {
      this.busy = null;
      // A crashed worker already shows its own failure; keep it.
      if (this.phase !== "ready") return;
      this.updateGenerate();
      if (error.kind === "form" && error.problems) this.showProblems(error.problems);
      else this.showFailure("generation", error, () => this.generate());
    }
  }

  focusFirstProblem() {
    const invalid = this.form.querySelector('[aria-invalid="true"]');
    if (invalid) {
      if (invalid.tagName === "FIELDSET" || invalid.closest("details:not([open])")) {
        const details = invalid.closest("details");
        if (details) details.open = true;
      }
      const target = invalid.matches("input, select, textarea") ? invalid : invalid.querySelector("input, select, textarea");
      (target || invalid).focus();
    } else if (!this.rules.hidden) {
      this.rules.setAttribute("tabindex", "-1");
      this.rules.focus();
    }
  }

  offerDownload(zip, meta) {
    if (this.download) URL.revokeObjectURL(this.download.url);
    const blob = new Blob([zip], { type: "application/zip" });
    this.download = { url: URL.createObjectURL(blob), filename: meta.filename };
    this.saveDownload();
  }

  saveDownload() {
    if (!this.download) return;
    const link = el("a", { href: this.download.url, download: this.download.filename, hidden: true });
    document.body.append(link);
    link.click();
    link.remove();
  }

  // ---------------------------------------------------------------- result

  renderResult(meta) {
    this.lastMeta = meta;
    clear(this.result);
    const count = (meta.files || []).length;
    const heading = el("h2", { id: "fkg-result-heading", tabindex: "-1", text: this.t("result_heading") });
    const again = el("button", { type: "button", className: "md-button", text: this.t("download_again") });
    again.addEventListener("click", () => this.saveDownload());
    this.result.append(heading,
      el("p", { className: "fkg-done" }, el("span", { className: "fkg-icon", "aria-hidden": "true", text: "✓" }),
        this.t("generated", { filename: meta.filename, count })),
      el("div", { className: "fkg-row" }, again));

    const guide = this.model.guide || {};
    const stepsSection = el("section", { className: "fkg-steps", "aria-labelledby": "fkg-steps-heading" },
      el("h3", { id: "fkg-steps-heading", text: guide.next_steps || "" }));
    stepsSection.append(this.renderOsToggle("steps"));
    this.stepsList = el("ol", { className: "fkg-step-list" });
    stepsSection.append(this.stepsList);
    if (guide.same_in_readme) stepsSection.append(el("p", { className: "fkg-help" }, inlineText(guide.same_in_readme)));
    this.result.append(stepsSection);
    this.renderSteps();

    const sections = meta.feature_sections || [];
    if (sections.length) {
      const features = el("section", { className: "fkg-features", "aria-labelledby": "fkg-features-heading" },
        el("h3", { id: "fkg-features-heading", text: this.t("features_heading") }));
      for (const section of sections) features.append(this.renderFeatureSection(section));
      this.result.append(features);
    }

    const messages = meta.messages || [];
    if (messages.length) {
      const list = el("ul", {}, messages.map((message) => {
        const text = typeof message === "string" ? message : [message.title, message.text].filter(Boolean).join(": ");
        return el("li", { lang: "en" }, text);
      }));
      this.result.append(el("details", { className: "fkg-messages" }, el("summary", { text: this.t("details_heading") }), list));
    }

    this.result.hidden = false;
    this.announce(this.t("generated", { filename: meta.filename, count }));
    heading.focus();
  }

  // Two radio groups (command box and next steps) share one choice.
  renderOsToggle(place) {
    const set = el("fieldset", { className: "fkg-os" }, el("legend", { text: this.t("os_label") }));
    for (const [value, key] of [["posix", "os_posix"], ["windows", "os_windows"]]) {
      const id = "fkg-os-" + place + "-" + value;
      const input = el("input", { type: "radio", name: "fkg-os-" + place, id, value });
      input.dataset.os = value;
      input.checked = (value === "windows") === this.windows;
      input.addEventListener("change", () => this.setWindows(value === "windows"));
      set.append(el("span", { className: "fkg-os-option" }, input, el("label", { for: id, text: this.t(key) })));
    }
    return set;
  }

  setWindows(windows) {
    this.windows = windows;
    for (const input of this.mount.querySelectorAll("input[data-os]")) input.checked = (input.value === "windows") === windows;
    this.showCommand();
    this.renderSteps();
  }

  renderSteps() {
    if (!this.stepsList || !this.lastMeta) return;
    clear(this.stepsList);
    const meta = this.lastMeta;
    const steps = (this.windows && meta.next_steps_windows) || meta.next_steps || [];
    for (const step of steps) {
      const item = el("li", {}, el("p", {}, inlineText(step.text)));
      // Each command carries its Windows line ("windows") when it differs.
      const commands = (step.commands || []).map((command) => {
        if (typeof command === "string") return command;
        return this.windows && command.windows ? command.windows : command.text;
      });
      if (commands.length) item.append(el("pre", { className: "fkg-step-code" }, el("code", { text: commands.join("\n") })));
      this.stepsList.append(item);
    }
  }

  renderFeatureSection(section) {
    const block = el("div", { className: "fkg-feature" }, el("h4", { text: section.heading }));
    if (section.text) block.append(el("p", {}, inlineText(section.text)));
    const facts = el("dl", {});
    if (section.files && section.files.length) {
      facts.append(el("dt", { text: this.t("files_label") }),
        el("dd", {}, section.files.map((file, index) => [index ? ", " : "", el("code", { text: file })])));
    }
    if (section.settings && section.settings.length) {
      facts.append(el("dt", { text: this.t("settings_label") }),
        el("dd", {}, section.settings.map((name, index) => [index ? ", " : "", el("code", { text: name })])));
    }
    if (facts.childNodes.length) block.append(facts);
    if (section.link && isHttpsURL(section.link)) {
      block.append(el("p", {}, el("a", { href: section.link, rel: "noopener", target: "_blank", text: this.t("docs_link") })));
    }
    return block;
  }

  // ---------------------------------------------------------------- status and failures

  // The status line keeps its state ("Ready.") and adds the latest event.
  announce(text) {
    if (this.phase === "ready") this.statusNote.textContent = " " + text;
    else this.statusText.textContent = text;
  }

  setStage(stage) {
    this.mount.dataset.fkgState = "starting";
    this.statusText.textContent = this.t(STAGE_KEYS[stage] || "loading_runtime");
    this.statusNote.textContent = " " + this.t("loading_note");
  }

  clearAlert() {
    clear(this.alert);
    this.alert.hidden = true;
  }

  cliPointer() {
    const link = el("a", { href: new URL("../installation/", document.baseURI).href, text: this.t("installation_link") });
    return el("p", {}, this.t("cli_pointer"), " ", link);
  }

  showFailure(kind, error, retry) {
    clear(this.alert);
    const messageKey = { load: "load_failed", generation: "generation_failed" }[kind] || "generation_failed";
    this.alert.append(el("p", { className: "fkg-box-title" },
      el("span", { className: "fkg-icon", "aria-hidden": "true", text: "!" }), this.t(messageKey)));
    if (error && error.message) {
      this.alert.append(el("details", {}, el("summary", { text: this.t("error_details") }),
        el("pre", { lang: "en" }, el("code", { text: error.message }))));
    }
    const actions = el("div", { className: "fkg-row" });
    if (retry) {
      const button = el("button", { type: "button", className: "md-button md-button--primary", text: this.t("retry") });
      button.addEventListener("click", () => {
        this.clearAlert();
        retry();
        // The button is gone; keep keyboard focus near the new status.
        this.status.setAttribute("tabindex", "-1");
        this.status.focus();
      });
      actions.append(button);
    }
    const issues = this.issuesURL();
    if (issues && kind === "generation") actions.append(el("a", { href: issues, rel: "noopener", className: "md-button", text: this.t("report_issue") }));
    if (actions.childNodes.length) this.alert.append(actions);
    this.alert.append(this.cliPointer());
    this.alert.hidden = false;
  }

  issuesURL() {
    const source = document.querySelector("a.md-source");
    if (!source || !isHttpsURL(source.href)) return null;
    return source.href.replace(/\/$/, "") + "/issues/new";
  }

  // ---------------------------------------------------------------- worker

  startWorker() {
    if (this.worker) this.worker.terminate();
    this.worker = null;
    this.phase = "starting";
    this.mount.dataset.fkgState = "starting";
    this.status.hidden = false;
    this.setStage("runtime");
    this.updateGenerate();
    let answered = false;
    let worker;
    try {
      worker = new Worker(new URL("./web-generator-worker.mjs", import.meta.url), { type: "module" });
    } catch (error) {
      this.unsupported();
      return;
    }
    this.worker = worker;
    worker.addEventListener("message", (event) => {
      answered = true;
      this.onWorkerMessage(event.data);
    });
    worker.addEventListener("error", (event) => {
      event.preventDefault();
      if (!answered) this.unsupported();
      else this.workerCrashed(event.message);
    });
    worker.postMessage({ type: "ping" });
    worker.postMessage({ type: "start", assetsURL: this.assetsURL });
  }

  onWorkerMessage(message) {
    if (message.type === "pong") return;
    if (message.type === "stage") return this.setStage(message.stage);
    if (message.type === "ready") return this.onReady(message.manifest);
    if (message.type === "failed") return this.onLoadFailed(message.error);
    const pending = this.requests.get(message.id);
    if (!pending) return;
    this.requests.delete(message.id);
    if (message.ok) pending.resolve(message.result);
    else {
      const error = new Error(message.error.message);
      error.kind = message.error.kind;
      if (message.error.problems) error.problems = message.error.problems;
      pending.reject(error);
    }
  }

  request(type, form) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      if (!this.worker) {
        const error = new Error("the generator is not running");
        error.kind = "internal";
        reject(error);
        return;
      }
      this.requests.set(id, { resolve, reject });
      this.worker.postMessage({ id, type, form, lang: this.lang });
    });
  }

  onReady(manifest) {
    this.phase = "ready";
    this.manifest = manifest;
    this.mount.dataset.fkgState = "ready";
    this.statusText.textContent = this.t("ready");
    this.statusNote.textContent = "";
    this.renderFooter();
    this.scheduleCheck(0);
  }

  onLoadFailed(error) {
    this.phase = "failed";
    this.mount.dataset.fkgState = "failed";
    this.status.hidden = true;
    if (error && error.kind === "missing") {
      clear(this.alert);
      this.alert.append(el("p", {}, this.t("assets_missing")));
      this.alert.hidden = false;
    } else {
      this.showFailure("load", error, () => this.startWorker());
    }
    this.updateGenerate();
  }

  workerCrashed(message) {
    // Enter the failed state first: the pending requests rejected below see
    // phase "failed" and leave this alert alone.
    this.phase = "failed";
    this.busy = null;
    clearTimeout(this.checkTimer);
    for (const pending of this.requests.values()) {
      const error = new Error(message || "worker error");
      error.kind = "internal";
      pending.reject(error);
    }
    this.requests.clear();
    if (this.worker) this.worker.terminate();
    this.worker = null;
    this.mount.dataset.fkgState = "failed";
    this.status.hidden = true;
    clear(this.alert);
    this.alert.append(el("p", { className: "fkg-box-title" },
      el("span", { className: "fkg-icon", "aria-hidden": "true", text: "!" }), this.t("load_failed")));
    if (message) {
      this.alert.append(el("details", {}, el("summary", { text: this.t("error_details") }),
        el("pre", { lang: "en" }, el("code", { text: message }))));
    }
    const reload = el("button", { type: "button", className: "md-button md-button--primary", text: this.t("reload") });
    reload.addEventListener("click", () => window.location.reload());
    this.alert.append(el("div", { className: "fkg-row" }, reload), this.cliPointer());
    this.alert.hidden = false;
    this.updateGenerate();
  }

  unsupported() {
    if (this.worker) this.worker.terminate();
    this.worker = null;
    showMessage(this.mount, "unsupported", [this.t("unsupported_browser")], this.cliPointer());
  }
}

// Replaces the generator with one message (unsupported browser, missing files).
function showMessage(mount, state, texts, extra) {
  clear(mount);
  mount.classList.add("fkg-mounted");
  mount.dataset.fkgState = state;
  const box = el("div", { className: "fkg-alert", role: "alert" }, texts.map((text) => el("p", {}, text)), extra || null);
  mount.append(box);
}

async function loadStrings(lang) {
  const base = new URL("./web-generator-strings/", import.meta.url);
  const english = await fetchJSON(new URL("en.json", base));
  if (lang === "en") return english;
  try {
    return { ...english, ...(await fetchJSON(new URL(lang + ".json", base))) };
  } catch {
    return english;
  }
}

async function loadModel(assetsURL, lang) {
  try {
    return await fetchJSON(assetsURL + "model-" + lang + ".json");
  } catch (error) {
    if (lang === "en") throw error;
    return fetchJSON(assetsURL + "model-en.json");
  }
}

export async function mount(node = document.getElementById("fastkit-generator")) {
  if (!node || node.dataset.fkgMounted) return null;
  node.dataset.fkgMounted = "1";
  const lang = pageLanguage();
  const assetsURL = new URL("assets/fastkit-generator/", siteRoot(node)).href;
  let strings;
  try {
    strings = await loadStrings(lang);
  } catch {
    // Without strings there is no text of ours to show: swap the page's own
    // "starting" paragraph for its own failure paragraph (both in the page).
    const starting = node.querySelector(".fkg-static");
    const failed = node.querySelector(".fkg-static-failed");
    if (starting) starting.hidden = true;
    if (failed) failed.hidden = false;
    node.dataset.fkgState = "failed";
    return null;
  }
  const t = (key) => strings[key] || key;
  const installation = () => el("p", {}, t("cli_pointer"), " ",
    el("a", { href: new URL("../installation/", document.baseURI).href, text: t("installation_link") }));
  if (!supportsGenerator()) {
    showMessage(node, "unsupported", [t("unsupported_browser")], installation());
    return null;
  }
  let model;
  try {
    model = await loadModel(assetsURL, lang);
  } catch (error) {
    if (error.status === 404) {
      showMessage(node, "assets-missing", [t("assets_missing")]);
    } else {
      const retry = el("button", { type: "button", className: "md-button md-button--primary", text: t("retry") });
      retry.addEventListener("click", () => {
        delete node.dataset.fkgMounted;
        mount(node);
      });
      showMessage(node, "failed", [t("load_failed")], [el("div", { className: "fkg-row" }, retry), installation()]);
      retry.focus();
    }
    return null;
  }
  const generator = new Generator(node, { lang, strings, model, assetsURL });
  generator.render();
  generator.startWorker();
  return generator;
}

mount();
