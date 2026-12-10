/* Weekly router restart editor. All changes go through the HA options flow. */
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
const SR = {
  title: "Nedeljni raspored iz HA", on: "Uključen", off: "Isključen", edit: "Izmeni raspored",
  enable: "Automatski restart", add: "Dodaj termin", remove: "Ukloni termin",
  save: "Sačuvaj", cancel: "Otkaži", empty: "Nema zakazanih termina.",
  days: ["Pon", "Uto", "Sre", "Čet", "Pet", "Sub", "Ned"], time: "Vreme",
  full: ["Ponedeljak", "Utorak", "Sreda", "Četvrtak", "Petak", "Subota", "Nedelja"],
  invalid: "Za svaki termin izaberi vreme i bar jedan dan.", first: "Dodaj termin pre uključivanja.",
  stale: "Raspored je promenjen u drugoj sesiji. Otkaži izmene i ponovo ga otvori.",
  failed: "Čuvanje nije uspelo. Pokušaj ponovo.", saved: "Raspored je sačuvan.",
  missing: "Raspored rutera nije dostupan.", saving: "Čuvanje…",
};
const EN = {
  title: "Weekly restart from HA", on: "On", off: "Off", edit: "Edit schedule",
  enable: "Automatic restart", add: "Add time", remove: "Remove time",
  save: "Save", cancel: "Cancel", empty: "No scheduled times.",
  days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], time: "Time",
  full: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
  invalid: "Choose a time and at least one day for each entry.", first: "Add a time before enabling.",
  stale: "Another session changed the schedule. Cancel and reopen it.",
  failed: "Could not save. Please try again.", saved: "Schedule saved.",
  missing: "Router schedule unavailable.", saving: "Saving…",
};
const styles = `
  :host{display:block}ha-card{padding:16px;color:var(--primary-text-color)}
  h2{font:var(--ha-font-size-l,18px)/1.3 var(--ha-font-family-body,sans-serif);font-weight:600;margin:0}
  header,.line,footer,.edit-time,.master{display:flex;align-items:center;gap:12px}
  header,.edit-time{justify-content:space-between}
  header{margin-bottom:12px}.head{display:flex;align-items:center;gap:9px}
  .state,.muted,.zone{color:var(--secondary-text-color);font-size:.85rem}
  .line{padding:5px 0;flex-wrap:wrap}.line strong{font-size:1.12rem;font-variant-numeric:tabular-nums}
  .zone{margin:7px 0}.master{min-height:42px}.master input{width:20px;height:20px;accent-color:var(--primary-color)}
  fieldset{padding:12px 0;border:0;border-top:1px solid var(--divider-color);min-width:0;margin:4px 0 8px}
  .days{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;margin-top:9px}
  button,input{font:inherit}button{cursor:pointer;border:0;background:transparent;color:var(--primary-color);min-height:40px;border-radius:9px;padding:4px 10px}
  button:focus-visible,input:focus-visible{outline:2px solid var(--primary-color);outline-offset:1px}
  .day{padding:2px 0;font-size:.8rem;color:var(--secondary-text-color);background:var(--secondary-background-color)}
  .day[aria-pressed=true]{background:var(--primary-color);color:var(--text-primary-color,white);font-weight:700}
  input[type=time]{padding:5px 7px;border:1px solid var(--divider-color);border-radius:7px;min-height:30px;color:var(--primary-text-color);background:var(--card-background-color);color-scheme:inherit}
  .edit-time label{display:flex;gap:10px;align-items:center}
  footer{flex-wrap:wrap;justify-content:flex-end;margin-top:7px}button.primary{background:var(--primary-color);color:var(--text-primary-color,white)}
  .edit{padding-inline:0;font-weight:600}.icon{width:40px;padding:0;color:var(--secondary-text-color)}.status:not(:empty){padding-top:8px}.status{font-size:.9rem}
`;
function schedule(enabled, periods) {
  return {enabled, periods: periods.map(p => ({
    days: DAYS.filter(day => p.days.includes(day)), time: p.time.slice(0, 5),
  }))};
}

class HuaweiRestartCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.shadowRoot.addEventListener("click", e => this.clicked(e));
    this.shadowRoot.addEventListener("input", e => {
      if (!this.draft) return;
      if (e.target.type === "time") this.draft.periods[Number(e.target.dataset.index)].time = e.target.value;
      if (e.target.type === "checkbox") this.draft.enabled = e.target.checked;
    });
  }
  setConfig(config) {
    if (!config.entity) throw new Error("Set entity to the router restart schedule switch.");
    this.config = config;
    this.draft = undefined;
    this.signature = undefined;
    this.render();
  }
  set hass(hass) {
    this._hass = hass;
    const state = hass.states[this.config?.entity];
    const signature = JSON.stringify([state?.state, state?.attributes.periods, hass.language, hass.config.time_zone]);
    if (signature === this.signature) return;
    this.signature = signature;
    this.current = state && Array.isArray(state.attributes.periods)
      ? schedule(state.state === "on", state.attributes.periods) : undefined;
    if (!this.draft) this.render();
  }
  get words() {
    return /^(sr|hr|bs)/i.test(this.config?.language || this._hass?.language || "") ? SR : EN;
  }
  getCardSize() { return 3; }
  render() {
    const t = this.words, root = this.shadowRoot;
    if (!this.current) {
      root.innerHTML = '<style>'+styles+'</style><ha-card>'+t.missing+'</ha-card>';
      return;
    }
    const data = this.draft || this.current;
    let body;
    if (this.draft) {
      body = '<label class="master"><input type="checkbox" '+(data.enabled?'checked':'')+'>'+t.enable+'</label>';
      data.periods.forEach((p,i) => {
        body += '<fieldset><div class="edit-time"><label>'+t.time+'<input type="time" data-index="'+i+'"></label>'+
          '<button class="icon" data-action="remove" data-index="'+i+'" aria-label="'+t.remove+'" title="'+t.remove+'"><ha-icon icon="mdi:delete-outline"></ha-icon></button></div><div class="days">';
        DAYS.forEach((day,j) => {
          body += '<button class="day" data-action="day" data-day="'+day+'" data-index="'+i+'" aria-label="'+t.full[j]+'" aria-pressed="'+p.days.includes(day)+'">'+t.days[j]+'</button>';
        });
        body += '</div></fieldset>';
      });
      body += '<button class="edit" data-action="add">+ '+t.add+'</button>'+
        '<footer><button data-action="cancel">'+t.cancel+'</button><button class="primary" data-action="save">'+(this.busy?t.saving:t.save)+'</button></footer>';
    } else {
      body = data.periods.map(p => '<div class="line"><strong></strong><span>'+
        p.days.map(day=>t.days[DAYS.indexOf(day)]).join(' · ')+'</span></div>').join('') || '<div class="muted">'+t.empty+'</div>';
      body += '<button class="edit" data-action="edit">'+t.edit+'</button>';
    }
    root.innerHTML = '<style>'+styles+'</style><ha-card><header><div class="head"><ha-icon icon="mdi:calendar-clock"></ha-icon><h2>'+t.title+
      '</h2></div><span class="state">'+(data.enabled?t.on:t.off)+'</span></header><div class="zone"></div>'+body+'<div class="status" role="status"></div></ha-card>';
    root.querySelector(".zone").textContent = this._hass.config.time_zone;
    root.querySelectorAll('input[type=time]').forEach((el,i)=>{el.value=data.periods[i].time;});
    root.querySelectorAll('.line strong').forEach((el,i)=>{el.textContent=data.periods[i].time;});
    root.querySelector(".status").textContent = this.message || "";
    if (this.busy) root.querySelectorAll("input,button").forEach(el => {el.disabled = true;});
  }
  clicked(event) {
    const button = event.target.closest("button");
    if (!button || this.busy) return;
    const i = Number(button.dataset.index), action = button.dataset.action;
    if (action === "edit") {
      this.draft = schedule(this.current.enabled, this.current.periods);
      this.baseline = JSON.stringify(this.draft);
    } else if (action === "cancel") {
      this.draft = undefined;
    } else if (action === "add") {
      this.draft.periods.push({days:[], time:"04:00"});
    } else if (action === "remove") {
      this.draft.periods.splice(i,1);
    } else if (action === "day") {
      const p = this.draft.periods[i], day = button.dataset.day;
      p.days = DAYS.filter(d => d === day ? !p.days.includes(d) : p.days.includes(d));
      button.setAttribute("aria-pressed", String(p.days.includes(day)));
      return;
    } else if (action === "save") {
      void this.save();
      return;
    }
    this.message = "";
    this.render();
  }
  async save() {
    const t = this.words, hass = this._hass, draft = this.draft;
    if (draft.periods.some(p => !p.days.length || !/^([01]\d|2[0-3]):[0-5]\d$/.test(p.time))) {
      this.message = t.invalid; this.render(); return;
    }
    if (draft.enabled && !draft.periods.length) {
      this.message = t.first; this.render(); return;
    }
    this.busy = true;
    this.message = "";
    this.render();
    const api = "config/config_entries/options/flow";
    let flowId;
    try {
      const flow = await hass.callApi("POST", api, {handler: hass.states[this.config.entity].attributes.config_entry_id});
      flowId = flow.flow_id;
      const fields = Object.fromEntries(flow.data_schema.map(f => [f.name, f.default]));
      if (this.baseline !== JSON.stringify(schedule(fields.restart_enabled, fields.periods))) throw new Error(t.stale);
      const result = await hass.callApi("POST", api+"/"+flowId, {
        interval: fields.interval, restart_enabled: draft.enabled, periods: draft.periods,
      });
      if (result.type === "abort") throw new Error(t.stale);
      if (result.type !== "create_entry") throw new Error(t.failed);
      flowId = undefined;
      this.current = schedule(draft.enabled, draft.periods);
      this.draft = undefined;
      this.message = t.saved;
    } catch (err) {
      this.message = err.message === t.stale ? t.stale : t.failed;
    } finally {
      if (flowId) await hass.callApi("DELETE", api+"/"+flowId).catch(()=>{});
      this.busy = false;
      this.render();
    }
  }
}
if (!customElements.get("huawei-ont-restart-card")) customElements.define("huawei-ont-restart-card", HuaweiRestartCard);
