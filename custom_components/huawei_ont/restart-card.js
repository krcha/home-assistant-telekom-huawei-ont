/* Both editors use the same Home Assistant options forms as the integration page. */
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;
const SR = {
  title: "Automatski restart",
  weekly: "Po danima u nedelji",
  router: "Posle više dana rada",
  weeklyHint: "Home Assistant pokreće restart u izabrano vreme.",
  routerHint:
    "Ruter bira trenutak sa slabim saobraćajem i kad je Home Assistant ugašen.",
  on: "Uključeno",
  off: "Isključeno",
  unavailable: "Nedostupno",
  edit: "Izmeni",
  editWeekly: "Izmeni nedeljni raspored",
  editRouter: "Izmeni pravilo rutera",
  enableWeekly: "Uključi nedeljni raspored",
  enableRouter: "Uključi restart na ruteru",
  interval: "Posle koliko dana rada?",
  custom: "Drugi broj dana",
  daysInput: "Broj dana (1–365)",
  window: "Kada je restart dozvoljen?",
  from: "Od",
  to: "Do",
  routerTime: "Lokalno vreme rutera",
  days: ["Pon", "Uto", "Sre", "Čet", "Pet", "Sub", "Ned"],
  full: [
    "Ponedeljak",
    "Utorak",
    "Sreda",
    "Četvrtak",
    "Petak",
    "Subota",
    "Nedelja",
  ],
  after: (n) => "Posle " + n + " dana rada",
  dayCount: (n) => n + (n === 1 ? " dan" : " dana"),
  time: "Vreme",
  add: "Dodaj termin",
  remove: "Ukloni termin",
  empty: "Nema sačuvanih termina.",
  save: "Sačuvaj",
  cancel: "Otkaži",
  saving: "Čuvanje…",
  saved: "Izmene su sačuvane.",
  noDays: "Za svaki termin izaberi vreme i bar jedan dan.",
  emptyOn: "Dodaj termin pre uključivanja.",
  badDays: "Unesi ceo broj od 1 do 365.",
  badWindow: "Kraj mora biti posle početka, istog dana.",
  changed: "Podešavanja su promenjena. Zatvori editor i ponovo ga otvori.",
  failed: "Izmene nisu potvrđene. Proveri vezu sa ruterom i pokušaj ponovo.",
  missing: "Podešavanja rutera trenutno nisu dostupna.",
  both: "Oba rasporeda su uključena i mogu zasebno da pokrenu restart.",
};
const EN = {
  title: "Automatic restart",
  weekly: "On selected weekdays",
  router: "After days of uptime",
  weeklyHint: "Home Assistant restarts the router at the selected time.",
  routerHint:
    "The router waits for low traffic and can restart while Home Assistant is offline.",
  on: "Enabled",
  off: "Off",
  unavailable: "Unavailable",
  edit: "Edit",
  editWeekly: "Edit weekly schedule",
  editRouter: "Edit router rule",
  enableWeekly: "Enable weekly schedule",
  enableRouter: "Enable router-managed restart",
  interval: "How long should the router run?",
  custom: "Custom interval",
  daysInput: "Days (1–365)",
  window: "When may the router restart?",
  from: "From",
  to: "Until",
  routerTime: "Router local time",
  days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  full: [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
  ],
  after: (n) => "After " + n + (n === 1 ? " day of uptime" : " days of uptime"),
  dayCount: (n) => n + (n === 1 ? " day" : " days"),
  time: "Time",
  add: "Add time",
  remove: "Remove time",
  empty: "No saved times.",
  save: "Save",
  cancel: "Cancel",
  saving: "Saving…",
  saved: "Changes saved.",
  noDays: "Choose a time and at least one weekday for each entry.",
  emptyOn: "Add a time before enabling.",
  badDays: "Enter a whole number from 1 to 365.",
  badWindow: "The end must follow the start on the same day.",
  changed: "The settings have changed. Close and reopen the editor.",
  failed: "Changes could not be confirmed. Check the connection and try again.",
  missing: "Router settings are currently unavailable.",
  both: "Both schedules are enabled and can restart the router independently.",
};
const styles = `
  :host{display:block} *{box-sizing:border-box} ha-card{display:block;padding:16px;color:var(--primary-text-color)}
  h2,h3,p,fieldset{margin:0} h2{font-size:1.15rem;line-height:1.4;font-weight:600}
  h3,legend{font-size:1rem;font-weight:600} section{padding:14px 0 0} section+section{border-top:1px solid var(--divider-color);margin-top:12px}
  .row,.actions,.head,.days,.clock,.slot-head{display:flex;align-items:center;gap:8px}
  .row,.slot-head{justify-content:space-between}.head{flex-wrap:wrap;gap:4px 10px}.state,.hint,small{color:var(--secondary-text-color);font-size:.85rem;line-height:1.45}
  .state.active{color:var(--primary-text-color);font-weight:600}.summary{font-variant-numeric:tabular-nums;line-height:1.5;margin-top:3px}
  .hint{margin-top:4px}.notice{margin-top:12px}.status:empty{display:none}.status{margin-top:10px}.error{color:var(--error-color)}
  form{margin-top:12px} fieldset{border:0;padding:0;min-width:0} fieldset:disabled{opacity:.7}
  .group,.slot{margin-top:12px} legend{padding:0}.clock{flex-wrap:wrap;gap:12px}.clock label{flex:1 1 90px;min-width:0}
  label.field{display:grid;gap:4px}.check{display:flex;align-items:center;gap:8px;min-height:44px}
  input,select,button{font:inherit}input:not([type=checkbox]),select{width:100%;min-width:0;padding:8px;border:1px solid var(--divider-color);border-radius:8px;background:var(--card-background-color);color:inherit;min-height:42px}
  input[type=checkbox]{width:20px;height:20px;accent-color:var(--primary-color)}button{cursor:pointer;color:var(--primary-color);background:transparent;border:0;border-radius:8px;min-height:42px;padding:5px 10px}
  button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
  .days{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;margin-top:8px}.day{padding:2px 0;background:var(--secondary-background-color);color:var(--secondary-text-color);font-size:.8rem}
  .day[aria-pressed=true],.primary{background:var(--primary-color);color:var(--text-primary-color,white);font-weight:600}
  .actions{justify-content:flex-end;flex-wrap:wrap;margin-top:12px}.slot+.slot{border-top:1px solid var(--divider-color);padding-top:10px}.slot-head label{max-width:12em}
  .edit,.remove{flex:none}.edit[aria-expanded=true]{display:none}
`;
function element(tag, text, css) {
  const out = document.createElement(tag);
  if (text !== undefined) out.textContent = text;
  if (css) out.className = css;
  return out;
}
function button(text, handler, css) {
  const b = element("button", text, css);
  b.type = "button";
  b.addEventListener("click", handler);
  return b;
}
function weekly(enabled, periods) {
  return {
    enabled,
    periods: periods.map((p) => ({
      days: DAYS.filter((d) => p.days.includes(d)),
      time: p.time.slice(0, 5),
    })),
  };
}
function native(p) {
  return {
    enabled: p.enabled,
    days: Number(p.days),
    start: p.start.slice(0, 5),
    end: p.end.slice(0, 5),
  };
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

class HuaweiRestartCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }
  setConfig(config) {
    if (!config.entity)
      throw new Error("Choose the router's Restart schedule switch.");
    this.config = config;
    this.editing = null;
    this.signature = null;
    if (this._hass) this.hass = this._hass;
  }
  set hass(hass) {
    this._hass = hass;
    const s = hass.states[this.config?.entity];
    const sig = JSON.stringify([
      s?.state,
      s?.attributes.periods,
      s?.attributes.router_policy,
      hass.language,
      hass.config.time_zone,
    ]);
    if (sig === this.signature) return;
    this.signature = sig;
    this.current = {
      weekly:
        s &&
        ["on", "off"].includes(s.state) &&
        Array.isArray(s.attributes.periods)
          ? weekly(s.state === "on", s.attributes.periods)
          : null,
      router: s?.attributes.router_policy
        ? native(s.attributes.router_policy)
        : null,
    };
    if (!this.editing) this.render();
  }
  get t() {
    return /^(sr|hr|bs)/i.test(this.config?.language || this._hass.language)
      ? SR
      : EN;
  }
  getCardSize() {
    return this.editing ? 7 : 4;
  }
  begin(mode) {
    this.editing = mode;
    this.baseline = structuredClone(this.current[mode]);
    this.draft = structuredClone(this.baseline);
    this.feedback = "";
    this.render();
    this.shadowRoot.querySelector(".check input").focus();
  }
  finish(text = "") {
    const mode = this.editing;
    this.editing = null;
    this.feedback = text;
    this.render();
    this.shadowRoot.querySelector(".edit." + mode)?.focus();
  }
  render() {
    const t = this.t,
      card = element("ha-card");
    card.append(element("h2", t.title));
    for (const mode of ["weekly", "router"]) {
      const data = this.current[mode],
        section = element("section"),
        row = element("div", undefined, "row");
      const head = element("div", undefined, "head");
      head.append(
        element("h3", t[mode]),
        element(
          "span",
          data ? (data.enabled ? t.on : t.off) : t.unavailable,
          "state" + (data?.enabled ? " active" : ""),
        ),
      );
      row.append(head);
      const edit = button(t.edit, () => this.begin(mode), "edit " + mode);
      edit.setAttribute(
        "aria-label",
        mode === "weekly" ? t.editWeekly : t.editRouter,
      );
      edit.setAttribute("aria-expanded", String(this.editing === mode));
      edit.disabled = !data || !!this.editing;
      row.append(edit);
      section.append(row);
      if (data && this.editing === mode) section.append(this.form(mode));
      else if (data) {
        if (mode === "router")
          section.append(
            element(
              "p",
              t.after(data.days) + " · " + data.start + "–" + data.end,
              "summary",
            ),
          );
        else if (!data.periods.length)
          section.append(element("p", t.empty, "summary"));
        else
          for (const p of data.periods)
            section.append(
              element(
                "p",
                p.days.map((d) => t.days[DAYS.indexOf(d)]).join(" · ") +
                  "   " +
                  p.time,
                "summary",
              ),
            );
        section.append(
          element("p", mode === "router" ? t.routerHint : t.weeklyHint, "hint"),
        );
      }
      card.append(section);
    }
    if (this.current.weekly?.enabled && this.current.router?.enabled)
      card.append(element("p", t.both, "notice"));
    const status = element("p", this.feedback || "", "status");
    status.setAttribute("role", "status");
    card.append(status);
    this.shadowRoot.replaceChildren(element("style", styles), card);
  }
  form(mode) {
    const t = this.t,
      d = this.draft,
      form = element("form"),
      fields = element("fieldset");
    form.noValidate = true;
    fields.disabled = !!this.busy;
    const toggle = element("input");
    toggle.type = "checkbox";
    toggle.checked = d.enabled;
    toggle.onchange = () => {
      d.enabled = toggle.checked;
    };
    const master = element("label", undefined, "check");
    master.append(toggle, mode === "weekly" ? t.enableWeekly : t.enableRouter);
    fields.append(master);
    if (mode === "router") this.routerFields(fields);
    else this.weeklyFields(fields);
    const message = element("p", this.error || "", "status error");
    message.setAttribute("role", "alert");
    fields.append(message);
    const actions = element("div", undefined, "actions"),
      save = element("button", this.busy ? t.saving : t.save, "primary");
    save.type = "submit";
    actions.append(
      button(t.cancel, () => {
        this.error = "";
        this.finish();
      }),
      save,
    );
    fields.append(actions);
    form.append(fields);
    form.onsubmit = (e) => {
      e.preventDefault();
      void this.save();
    };
    return form;
  }
  input(parent, label, type, value, update) {
    const wrap = element("label", undefined, "field"),
      input = element("input");
    input.type = type;
    input.value = value;
    input.oninput = () => {
      update(input.value);
      input.removeAttribute("aria-invalid");
    };
    wrap.append(label, input);
    parent.append(wrap);
    return input;
  }
  routerFields(parent) {
    const t = this.t,
      d = this.draft;
    const presets = [7, 15, 30],
      select = element("select"),
      label = element("label", undefined, "field group");
    for (const n of presets) select.add(new Option(t.dayCount(n), String(n)));
    select.add(new Option(t.custom, "custom"));
    select.value = presets.includes(d.days) ? String(d.days) : "custom";
    label.append(t.interval, select);
    parent.append(label);
    const custom = element("div", undefined, "group");
    const count = this.input(
      custom,
      t.daysInput,
      "number",
      String(d.days),
      (v) => {
        d.days = v === "" ? null : Number(v);
      },
    );
    count.min = "1";
    count.max = "365";
    count.step = "1";
    custom.hidden = select.value !== "custom";
    parent.append(custom);
    select.onchange = () => {
      custom.hidden = select.value !== "custom";
      if (custom.hidden) {
        d.days = Number(select.value);
        count.value = select.value;
      } else {
        count.focus();
        count.select();
      }
    };
    const window = element("fieldset", undefined, "group"),
      clocks = element("div", undefined, "clock");
    window.append(element("legend", t.window));
    this.input(clocks, t.from, "time", d.start, (v) => {
      d.start = v;
    });
    this.input(clocks, t.to, "time", d.end, (v) => {
      d.end = v;
    });
    window.append(clocks, element("small", t.routerTime));
    parent.append(window, element("p", t.routerHint, "hint"));
  }
  weeklyFields(parent) {
    const t = this.t,
      d = this.draft;
    parent.append(element("small", this._hass.config.time_zone));
    const slots = element("div");
    parent.append(slots);
    const draw = () => {
      slots.replaceChildren();
      for (const [i, p] of d.periods.entries()) {
        const slot = element("fieldset", undefined, "slot"),
          head = element("div", undefined, "slot-head");
        this.input(head, t.time, "time", p.time, (v) => {
          p.time = v;
        });
        head.append(
          button(
            t.remove,
            () => {
              d.periods.splice(i, 1);
              draw();
              parent.querySelector(".add").focus();
            },
            "remove",
          ),
        );
        const days = element("div", undefined, "days");
        for (const [j, day] of DAYS.entries()) {
          const b = button(
            t.days[j],
            () => {
              p.days = DAYS.filter((n) =>
                n === day ? !p.days.includes(n) : p.days.includes(n),
              );
              b.setAttribute("aria-pressed", String(p.days.includes(day)));
            },
            "day",
          );
          b.setAttribute("aria-label", t.full[j]);
          b.setAttribute("aria-pressed", String(p.days.includes(day)));
          days.append(b);
        }
        slot.append(head, days);
        slots.append(slot);
      }
    };
    draw();
    parent.append(
      button(
        "+ " + t.add,
        () => {
          d.periods.push({ days: [], time: "04:00" });
          draw();
          slots.lastElementChild.querySelector("input").focus();
        },
        "add",
      ),
    );
  }
  warn(text, focus) {
    this.error = text;
    const alert = this.shadowRoot.querySelector("[role=alert]");
    if (alert) alert.textContent = text;
    if (focus) {
      focus.setAttribute("aria-invalid", "true");
      focus.focus();
    }
  }
  async save() {
    if (this.busy) return;
    const t = this.t,
      mode = this.editing,
      d = this.draft;
    if (mode === "router") {
      if (!Number.isInteger(d.days) || d.days < 1 || d.days > 365)
        return this.warn(
          t.badDays,
          this.shadowRoot.querySelector("input[type=number]"),
        );
      if (!CLOCK.test(d.start) || !CLOCK.test(d.end) || d.start >= d.end)
        return this.warn(
          t.badWindow,
          this.shadowRoot.querySelectorAll("input[type=time]")[1],
        );
    } else {
      if (d.periods.some((p) => !p.days.length || !CLOCK.test(p.time)))
        return this.warn(t.noDays);
      if (d.enabled && !d.periods.length) return this.warn(t.emptyOn);
    }
    this.error = "";
    this.busy = true;
    this.render();
    let id;
    const api = "config/config_entries/options/flow",
      hass = this._hass;
    try {
      if (!same(this.baseline, this.current[mode])) throw new Error(t.changed);
      const init = await hass.callApi("POST", api, {
        handler: hass.states[this.config.entity].attributes.config_entry_id,
      });
      id = init.flow_id;
      const form = await hass.callApi("POST", api + "/" + id, {
        next_step_id: mode,
      });
      if (form.type !== "form") throw new Error(t.missing);
      const fields = Object.fromEntries(
        form.data_schema.map((f) => [f.name, f.default]),
      );
      const previous =
        mode === "router"
          ? native(fields)
          : weekly(fields.restart_enabled, fields.periods);
      if (!same(this.baseline, previous)) throw new Error(t.changed);
      const values =
        mode === "router"
          ? d
          : { restart_enabled: d.enabled, periods: d.periods };
      const result = await hass.callApi("POST", api + "/" + id, values);
      if (result.type === "abort" && result.reason === "schedule_changed")
        throw new Error(t.changed);
      if (result.type !== "create_entry") throw new Error(t.failed);
      id = null;
      this.current[mode] = structuredClone(d);
      this.finish(t.saved);
    } catch (err) {
      this.error = [t.changed, t.missing].includes(err.message)
        ? err.message
        : t.failed;
    } finally {
      if (id) await hass.callApi("DELETE", api + "/" + id).catch(() => {});
      this.busy = false;
      if (this.editing) this.render();
    }
  }
}
if (!customElements.get("huawei-ont-restart-card"))
  customElements.define("huawei-ont-restart-card", HuaweiRestartCard);
