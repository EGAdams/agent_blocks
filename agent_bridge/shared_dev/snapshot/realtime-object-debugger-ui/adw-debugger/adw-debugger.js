var ui = Object.defineProperty;
var fi = (e, t, s) => t in e ? ui(e, t, { enumerable: !0, configurable: !0, writable: !0, value: s }) : e[t] = s;
var N = (e, t, s) => fi(e, typeof t != "symbol" ? t + "" : t, s);
/**
* @vue/shared v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
/*! #__NO_SIDE_EFFECTS__ */
// @__NO_SIDE_EFFECTS__
function Gs(e) {
  const t = /* @__PURE__ */ Object.create(null);
  for (const s of e.split(",")) t[s] = 1;
  return (s) => s in t;
}
const q = {}, ft = [], Oe = () => {
}, di = () => !1, os = (e) => e.charCodeAt(0) === 111 && e.charCodeAt(1) === 110 && // uppercase letter
(e.charCodeAt(2) > 122 || e.charCodeAt(2) < 97), qs = (e) => e.startsWith("onUpdate:"), ie = Object.assign, Js = (e, t) => {
  const s = e.indexOf(t);
  s > -1 && e.splice(s, 1);
}, hi = Object.prototype.hasOwnProperty, B = (e, t) => hi.call(e, t), k = Array.isArray, dt = (e) => ls(e) === "[object Map]", Jn = (e) => ls(e) === "[object Set]", F = (e) => typeof e == "function", Q = (e) => typeof e == "string", qe = (e) => typeof e == "symbol", Y = (e) => e !== null && typeof e == "object", zn = (e) => (Y(e) || F(e)) && F(e.then) && F(e.catch), Yn = Object.prototype.toString, ls = (e) => Yn.call(e), pi = (e) => ls(e).slice(8, -1), Xn = (e) => ls(e) === "[object Object]", zs = (e) => Q(e) && e !== "NaN" && e[0] !== "-" && "" + parseInt(e, 10) === e, It = /* @__PURE__ */ Gs(
  // the leading comma is intentional so empty string "" is also included
  ",key,ref,ref_for,ref_key,onVnodeBeforeMount,onVnodeMounted,onVnodeBeforeUpdate,onVnodeUpdated,onVnodeBeforeUnmount,onVnodeUnmounted"
), as = (e) => {
  const t = /* @__PURE__ */ Object.create(null);
  return (s) => t[s] || (t[s] = e(s));
}, gi = /-(\w)/g, Ge = as(
  (e) => e.replace(gi, (t, s) => s ? s.toUpperCase() : "")
), mi = /\B([A-Z])/g, lt = as(
  (e) => e.replace(mi, "-$1").toLowerCase()
), Zn = as((e) => e.charAt(0).toUpperCase() + e.slice(1)), _s = as(
  (e) => e ? `on${Zn(e)}` : ""
), Ke = (e, t) => !Object.is(e, t), vs = (e, ...t) => {
  for (let s = 0; s < e.length; s++)
    e[s](...t);
}, Qn = (e, t, s, n = !1) => {
  Object.defineProperty(e, t, {
    configurable: !0,
    enumerable: !1,
    writable: n,
    value: s
  });
}, bi = (e) => {
  const t = parseFloat(e);
  return isNaN(t) ? e : t;
};
let bn;
const cs = () => bn || (bn = typeof globalThis < "u" ? globalThis : typeof self < "u" ? self : typeof window < "u" ? window : typeof global < "u" ? global : {});
function ge(e) {
  if (k(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++) {
      const n = e[s], r = Q(n) ? yi(n) : ge(n);
      if (r)
        for (const i in r)
          t[i] = r[i];
    }
    return t;
  } else if (Q(e) || Y(e))
    return e;
}
const _i = /;(?![^(]*\))/g, vi = /:([^]+)/, wi = /\/\*[^]*?\*\//g;
function yi(e) {
  const t = {};
  return e.replace(wi, "").split(_i).forEach((s) => {
    if (s) {
      const n = s.split(vi);
      n.length > 1 && (t[n[0].trim()] = n[1].trim());
    }
  }), t;
}
function Je(e) {
  let t = "";
  if (Q(e))
    t = e;
  else if (k(e))
    for (let s = 0; s < e.length; s++) {
      const n = Je(e[s]);
      n && (t += n + " ");
    }
  else if (Y(e))
    for (const s in e)
      e[s] && (t += s + " ");
  return t.trim();
}
const Si = "itemscope,allowfullscreen,formnovalidate,ismap,nomodule,novalidate,readonly", xi = /* @__PURE__ */ Gs(Si);
function er(e) {
  return !!e || e === "";
}
const tr = (e) => !!(e && e.__v_isRef === !0), M = (e) => Q(e) ? e : e == null ? "" : k(e) || Y(e) && (e.toString === Yn || !F(e.toString)) ? tr(e) ? M(e.value) : JSON.stringify(e, sr, 2) : String(e), sr = (e, t) => tr(t) ? sr(e, t.value) : dt(t) ? {
  [`Map(${t.size})`]: [...t.entries()].reduce(
    (s, [n, r], i) => (s[ws(n, i) + " =>"] = r, s),
    {}
  )
} : Jn(t) ? {
  [`Set(${t.size})`]: [...t.values()].map((s) => ws(s))
} : qe(t) ? ws(t) : Y(t) && !k(t) && !Xn(t) ? String(t) : t, ws = (e, t = "") => {
  var s;
  return (
    // Symbol.description in es2019+ so we need to cast here to pass
    // the lib: es2016 check
    qe(e) ? `Symbol(${(s = e.description) != null ? s : t})` : e
  );
};
/**
* @vue/reactivity v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let pe;
class Ai {
  constructor(t = !1) {
    this.detached = t, this._active = !0, this.effects = [], this.cleanups = [], this._isPaused = !1, this.parent = pe, !t && pe && (this.index = (pe.scopes || (pe.scopes = [])).push(
      this
    ) - 1);
  }
  get active() {
    return this._active;
  }
  pause() {
    if (this._active) {
      this._isPaused = !0;
      let t, s;
      if (this.scopes)
        for (t = 0, s = this.scopes.length; t < s; t++)
          this.scopes[t].pause();
      for (t = 0, s = this.effects.length; t < s; t++)
        this.effects[t].pause();
    }
  }
  /**
   * Resumes the effect scope, including all child scopes and effects.
   */
  resume() {
    if (this._active && this._isPaused) {
      this._isPaused = !1;
      let t, s;
      if (this.scopes)
        for (t = 0, s = this.scopes.length; t < s; t++)
          this.scopes[t].resume();
      for (t = 0, s = this.effects.length; t < s; t++)
        this.effects[t].resume();
    }
  }
  run(t) {
    if (this._active) {
      const s = pe;
      try {
        return pe = this, t();
      } finally {
        pe = s;
      }
    }
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  on() {
    pe = this;
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  off() {
    pe = this.parent;
  }
  stop(t) {
    if (this._active) {
      this._active = !1;
      let s, n;
      for (s = 0, n = this.effects.length; s < n; s++)
        this.effects[s].stop();
      for (this.effects.length = 0, s = 0, n = this.cleanups.length; s < n; s++)
        this.cleanups[s]();
      if (this.cleanups.length = 0, this.scopes) {
        for (s = 0, n = this.scopes.length; s < n; s++)
          this.scopes[s].stop(!0);
        this.scopes.length = 0;
      }
      if (!this.detached && this.parent && !t) {
        const r = this.parent.scopes.pop();
        r && r !== this && (this.parent.scopes[this.index] = r, r.index = this.index);
      }
      this.parent = void 0;
    }
  }
}
function Ii() {
  return pe;
}
let G;
const ys = /* @__PURE__ */ new WeakSet();
class nr {
  constructor(t) {
    this.fn = t, this.deps = void 0, this.depsTail = void 0, this.flags = 5, this.next = void 0, this.cleanup = void 0, this.scheduler = void 0, pe && pe.active && pe.effects.push(this);
  }
  pause() {
    this.flags |= 64;
  }
  resume() {
    this.flags & 64 && (this.flags &= -65, ys.has(this) && (ys.delete(this), this.trigger()));
  }
  /**
   * @internal
   */
  notify() {
    this.flags & 2 && !(this.flags & 32) || this.flags & 8 || ir(this);
  }
  run() {
    if (!(this.flags & 1))
      return this.fn();
    this.flags |= 2, _n(this), or(this);
    const t = G, s = we;
    G = this, we = !0;
    try {
      return this.fn();
    } finally {
      lr(this), G = t, we = s, this.flags &= -3;
    }
  }
  stop() {
    if (this.flags & 1) {
      for (let t = this.deps; t; t = t.nextDep)
        Zs(t);
      this.deps = this.depsTail = void 0, _n(this), this.onStop && this.onStop(), this.flags &= -2;
    }
  }
  trigger() {
    this.flags & 64 ? ys.add(this) : this.scheduler ? this.scheduler() : this.runIfDirty();
  }
  /**
   * @internal
   */
  runIfDirty() {
    Rs(this) && this.run();
  }
  get dirty() {
    return Rs(this);
  }
}
let rr = 0, Ct, $t;
function ir(e, t = !1) {
  if (e.flags |= 8, t) {
    e.next = $t, $t = e;
    return;
  }
  e.next = Ct, Ct = e;
}
function Ys() {
  rr++;
}
function Xs() {
  if (--rr > 0)
    return;
  if ($t) {
    let t = $t;
    for ($t = void 0; t; ) {
      const s = t.next;
      t.next = void 0, t.flags &= -9, t = s;
    }
  }
  let e;
  for (; Ct; ) {
    let t = Ct;
    for (Ct = void 0; t; ) {
      const s = t.next;
      if (t.next = void 0, t.flags &= -9, t.flags & 1)
        try {
          t.trigger();
        } catch (n) {
          e || (e = n);
        }
      t = s;
    }
  }
  if (e) throw e;
}
function or(e) {
  for (let t = e.deps; t; t = t.nextDep)
    t.version = -1, t.prevActiveLink = t.dep.activeLink, t.dep.activeLink = t;
}
function lr(e) {
  let t, s = e.depsTail, n = s;
  for (; n; ) {
    const r = n.prevDep;
    n.version === -1 ? (n === s && (s = r), Zs(n), Ci(n)) : t = n, n.dep.activeLink = n.prevActiveLink, n.prevActiveLink = void 0, n = r;
  }
  e.deps = t, e.depsTail = s;
}
function Rs(e) {
  for (let t = e.deps; t; t = t.nextDep)
    if (t.dep.version !== t.version || t.dep.computed && (ar(t.dep.computed) || t.dep.version !== t.version))
      return !0;
  return !!e._dirty;
}
function ar(e) {
  if (e.flags & 4 && !(e.flags & 16) || (e.flags &= -17, e.globalVersion === Ot))
    return;
  e.globalVersion = Ot;
  const t = e.dep;
  if (e.flags |= 2, t.version > 0 && !e.isSSR && e.deps && !Rs(e)) {
    e.flags &= -3;
    return;
  }
  const s = G, n = we;
  G = e, we = !0;
  try {
    or(e);
    const r = e.fn(e._value);
    (t.version === 0 || Ke(r, e._value)) && (e._value = r, t.version++);
  } catch (r) {
    throw t.version++, r;
  } finally {
    G = s, we = n, lr(e), e.flags &= -3;
  }
}
function Zs(e, t = !1) {
  const { dep: s, prevSub: n, nextSub: r } = e;
  if (n && (n.nextSub = r, e.prevSub = void 0), r && (r.prevSub = n, e.nextSub = void 0), s.subs === e && (s.subs = n, !n && s.computed)) {
    s.computed.flags &= -5;
    for (let i = s.computed.deps; i; i = i.nextDep)
      Zs(i, !0);
  }
  !t && !--s.sc && s.map && s.map.delete(s.key);
}
function Ci(e) {
  const { prevDep: t, nextDep: s } = e;
  t && (t.nextDep = s, e.prevDep = void 0), s && (s.prevDep = t, e.nextDep = void 0);
}
let we = !0;
const cr = [];
function ze() {
  cr.push(we), we = !1;
}
function Ye() {
  const e = cr.pop();
  we = e === void 0 ? !0 : e;
}
function _n(e) {
  const { cleanup: t } = e;
  if (e.cleanup = void 0, t) {
    const s = G;
    G = void 0;
    try {
      t();
    } finally {
      G = s;
    }
  }
}
let Ot = 0;
class $i {
  constructor(t, s) {
    this.sub = t, this.dep = s, this.version = s.version, this.nextDep = this.prevDep = this.nextSub = this.prevSub = this.prevActiveLink = void 0;
  }
}
class Qs {
  constructor(t) {
    this.computed = t, this.version = 0, this.activeLink = void 0, this.subs = void 0, this.map = void 0, this.key = void 0, this.sc = 0;
  }
  track(t) {
    if (!G || !we || G === this.computed)
      return;
    let s = this.activeLink;
    if (s === void 0 || s.sub !== G)
      s = this.activeLink = new $i(G, this), G.deps ? (s.prevDep = G.depsTail, G.depsTail.nextDep = s, G.depsTail = s) : G.deps = G.depsTail = s, ur(s);
    else if (s.version === -1 && (s.version = this.version, s.nextDep)) {
      const n = s.nextDep;
      n.prevDep = s.prevDep, s.prevDep && (s.prevDep.nextDep = n), s.prevDep = G.depsTail, s.nextDep = void 0, G.depsTail.nextDep = s, G.depsTail = s, G.deps === s && (G.deps = n);
    }
    return s;
  }
  trigger(t) {
    this.version++, Ot++, this.notify(t);
  }
  notify(t) {
    Ys();
    try {
      for (let s = this.subs; s; s = s.prevSub)
        s.sub.notify() && s.sub.dep.notify();
    } finally {
      Xs();
    }
  }
}
function ur(e) {
  if (e.dep.sc++, e.sub.flags & 4) {
    const t = e.dep.computed;
    if (t && !e.dep.subs) {
      t.flags |= 20;
      for (let n = t.deps; n; n = n.nextDep)
        ur(n);
    }
    const s = e.dep.subs;
    s !== e && (e.prevSub = s, s && (s.nextSub = e)), e.dep.subs = e;
  }
}
const Ds = /* @__PURE__ */ new WeakMap(), nt = Symbol(
  ""
), Ps = Symbol(
  ""
), Rt = Symbol(
  ""
);
function se(e, t, s) {
  if (we && G) {
    let n = Ds.get(e);
    n || Ds.set(e, n = /* @__PURE__ */ new Map());
    let r = n.get(s);
    r || (n.set(s, r = new Qs()), r.map = n, r.key = s), r.track();
  }
}
function ke(e, t, s, n, r, i) {
  const o = Ds.get(e);
  if (!o) {
    Ot++;
    return;
  }
  const l = (c) => {
    c && c.trigger();
  };
  if (Ys(), t === "clear")
    o.forEach(l);
  else {
    const c = k(e), f = c && zs(s);
    if (c && s === "length") {
      const d = Number(n);
      o.forEach((p, g) => {
        (g === "length" || g === Rt || !qe(g) && g >= d) && l(p);
      });
    } else
      switch ((s !== void 0 || o.has(void 0)) && l(o.get(s)), f && l(o.get(Rt)), t) {
        case "add":
          c ? f && l(o.get("length")) : (l(o.get(nt)), dt(e) && l(o.get(Ps)));
          break;
        case "delete":
          c || (l(o.get(nt)), dt(e) && l(o.get(Ps)));
          break;
        case "set":
          dt(e) && l(o.get(nt));
          break;
      }
  }
  Xs();
}
function at(e) {
  const t = j(e);
  return t === e ? t : (se(t, "iterate", Rt), be(e) ? t : t.map(ne));
}
function us(e) {
  return se(e = j(e), "iterate", Rt), e;
}
const Ei = {
  __proto__: null,
  [Symbol.iterator]() {
    return Ss(this, Symbol.iterator, ne);
  },
  concat(...e) {
    return at(this).concat(
      ...e.map((t) => k(t) ? at(t) : t)
    );
  },
  entries() {
    return Ss(this, "entries", (e) => (e[1] = ne(e[1]), e));
  },
  every(e, t) {
    return De(this, "every", e, t, void 0, arguments);
  },
  filter(e, t) {
    return De(this, "filter", e, t, (s) => s.map(ne), arguments);
  },
  find(e, t) {
    return De(this, "find", e, t, ne, arguments);
  },
  findIndex(e, t) {
    return De(this, "findIndex", e, t, void 0, arguments);
  },
  findLast(e, t) {
    return De(this, "findLast", e, t, ne, arguments);
  },
  findLastIndex(e, t) {
    return De(this, "findLastIndex", e, t, void 0, arguments);
  },
  // flat, flatMap could benefit from ARRAY_ITERATE but are not straight-forward to implement
  forEach(e, t) {
    return De(this, "forEach", e, t, void 0, arguments);
  },
  includes(...e) {
    return xs(this, "includes", e);
  },
  indexOf(...e) {
    return xs(this, "indexOf", e);
  },
  join(e) {
    return at(this).join(e);
  },
  // keys() iterator only reads `length`, no optimisation required
  lastIndexOf(...e) {
    return xs(this, "lastIndexOf", e);
  },
  map(e, t) {
    return De(this, "map", e, t, void 0, arguments);
  },
  pop() {
    return yt(this, "pop");
  },
  push(...e) {
    return yt(this, "push", e);
  },
  reduce(e, ...t) {
    return vn(this, "reduce", e, t);
  },
  reduceRight(e, ...t) {
    return vn(this, "reduceRight", e, t);
  },
  shift() {
    return yt(this, "shift");
  },
  // slice could use ARRAY_ITERATE but also seems to beg for range tracking
  some(e, t) {
    return De(this, "some", e, t, void 0, arguments);
  },
  splice(...e) {
    return yt(this, "splice", e);
  },
  toReversed() {
    return at(this).toReversed();
  },
  toSorted(e) {
    return at(this).toSorted(e);
  },
  toSpliced(...e) {
    return at(this).toSpliced(...e);
  },
  unshift(...e) {
    return yt(this, "unshift", e);
  },
  values() {
    return Ss(this, "values", ne);
  }
};
function Ss(e, t, s) {
  const n = us(e), r = n[t]();
  return n !== e && !be(e) && (r._next = r.next, r.next = () => {
    const i = r._next();
    return i.value && (i.value = s(i.value)), i;
  }), r;
}
const Ti = Array.prototype;
function De(e, t, s, n, r, i) {
  const o = us(e), l = o !== e && !be(e), c = o[t];
  if (c !== Ti[t]) {
    const p = c.apply(e, i);
    return l ? ne(p) : p;
  }
  let f = s;
  o !== e && (l ? f = function(p, g) {
    return s.call(this, ne(p), g, e);
  } : s.length > 2 && (f = function(p, g) {
    return s.call(this, p, g, e);
  }));
  const d = c.call(o, f, n);
  return l && r ? r(d) : d;
}
function vn(e, t, s, n) {
  const r = us(e);
  let i = s;
  return r !== e && (be(e) ? s.length > 3 && (i = function(o, l, c) {
    return s.call(this, o, l, c, e);
  }) : i = function(o, l, c) {
    return s.call(this, o, ne(l), c, e);
  }), r[t](i, ...n);
}
function xs(e, t, s) {
  const n = j(e);
  se(n, "iterate", Rt);
  const r = n[t](...s);
  return (r === -1 || r === !1) && nn(s[0]) ? (s[0] = j(s[0]), n[t](...s)) : r;
}
function yt(e, t, s = []) {
  ze(), Ys();
  const n = j(e)[t].apply(e, s);
  return Xs(), Ye(), n;
}
const Mi = /* @__PURE__ */ Gs("__proto__,__v_isRef,__isVue"), fr = new Set(
  /* @__PURE__ */ Object.getOwnPropertyNames(Symbol).filter((e) => e !== "arguments" && e !== "caller").map((e) => Symbol[e]).filter(qe)
);
function Oi(e) {
  qe(e) || (e = String(e));
  const t = j(this);
  return se(t, "has", e), t.hasOwnProperty(e);
}
class dr {
  constructor(t = !1, s = !1) {
    this._isReadonly = t, this._isShallow = s;
  }
  get(t, s, n) {
    if (s === "__v_skip") return t.__v_skip;
    const r = this._isReadonly, i = this._isShallow;
    if (s === "__v_isReactive")
      return !r;
    if (s === "__v_isReadonly")
      return r;
    if (s === "__v_isShallow")
      return i;
    if (s === "__v_raw")
      return n === (r ? i ? Bi : mr : i ? gr : pr).get(t) || // receiver is not the reactive proxy, but has the same prototype
      // this means the receiver is a user proxy of the reactive proxy
      Object.getPrototypeOf(t) === Object.getPrototypeOf(n) ? t : void 0;
    const o = k(t);
    if (!r) {
      let c;
      if (o && (c = Ei[s]))
        return c;
      if (s === "hasOwnProperty")
        return Oi;
    }
    const l = Reflect.get(
      t,
      s,
      // if this is a proxy wrapping a ref, return methods using the raw ref
      // as receiver so that we don't have to call `toRaw` on the ref in all
      // its class methods
      re(t) ? t : n
    );
    return (qe(s) ? fr.has(s) : Mi(s)) || (r || se(t, "get", s), i) ? l : re(l) ? o && zs(s) ? l : l.value : Y(l) ? r ? br(l) : tn(l) : l;
  }
}
class hr extends dr {
  constructor(t = !1) {
    super(!1, t);
  }
  set(t, s, n, r) {
    let i = t[s];
    if (!this._isShallow) {
      const c = it(i);
      if (!be(n) && !it(n) && (i = j(i), n = j(n)), !k(t) && re(i) && !re(n))
        return c ? !1 : (i.value = n, !0);
    }
    const o = k(t) && zs(s) ? Number(s) < t.length : B(t, s), l = Reflect.set(
      t,
      s,
      n,
      re(t) ? t : r
    );
    return t === j(r) && (o ? Ke(n, i) && ke(t, "set", s, n) : ke(t, "add", s, n)), l;
  }
  deleteProperty(t, s) {
    const n = B(t, s);
    t[s];
    const r = Reflect.deleteProperty(t, s);
    return r && n && ke(t, "delete", s, void 0), r;
  }
  has(t, s) {
    const n = Reflect.has(t, s);
    return (!qe(s) || !fr.has(s)) && se(t, "has", s), n;
  }
  ownKeys(t) {
    return se(
      t,
      "iterate",
      k(t) ? "length" : nt
    ), Reflect.ownKeys(t);
  }
}
class Ri extends dr {
  constructor(t = !1) {
    super(!0, t);
  }
  set(t, s) {
    return !0;
  }
  deleteProperty(t, s) {
    return !0;
  }
}
const Di = /* @__PURE__ */ new hr(), Pi = /* @__PURE__ */ new Ri(), ki = /* @__PURE__ */ new hr(!0);
const ks = (e) => e, Vt = (e) => Reflect.getPrototypeOf(e);
function Fi(e, t, s) {
  return function(...n) {
    const r = this.__v_raw, i = j(r), o = dt(i), l = e === "entries" || e === Symbol.iterator && o, c = e === "keys" && o, f = r[e](...n), d = s ? ks : t ? Fs : ne;
    return !t && se(
      i,
      "iterate",
      c ? Ps : nt
    ), {
      // iterator protocol
      next() {
        const { value: p, done: g } = f.next();
        return g ? { value: p, done: g } : {
          value: l ? [d(p[0]), d(p[1])] : d(p),
          done: g
        };
      },
      // iterable protocol
      [Symbol.iterator]() {
        return this;
      }
    };
  };
}
function Kt(e) {
  return function(...t) {
    return e === "delete" ? !1 : e === "clear" ? void 0 : this;
  };
}
function Ni(e, t) {
  const s = {
    get(r) {
      const i = this.__v_raw, o = j(i), l = j(r);
      e || (Ke(r, l) && se(o, "get", r), se(o, "get", l));
      const { has: c } = Vt(o), f = t ? ks : e ? Fs : ne;
      if (c.call(o, r))
        return f(i.get(r));
      if (c.call(o, l))
        return f(i.get(l));
      i !== o && i.get(r);
    },
    get size() {
      const r = this.__v_raw;
      return !e && se(j(r), "iterate", nt), Reflect.get(r, "size", r);
    },
    has(r) {
      const i = this.__v_raw, o = j(i), l = j(r);
      return e || (Ke(r, l) && se(o, "has", r), se(o, "has", l)), r === l ? i.has(r) : i.has(r) || i.has(l);
    },
    forEach(r, i) {
      const o = this, l = o.__v_raw, c = j(l), f = t ? ks : e ? Fs : ne;
      return !e && se(c, "iterate", nt), l.forEach((d, p) => r.call(i, f(d), f(p), o));
    }
  };
  return ie(
    s,
    e ? {
      add: Kt("add"),
      set: Kt("set"),
      delete: Kt("delete"),
      clear: Kt("clear")
    } : {
      add(r) {
        !t && !be(r) && !it(r) && (r = j(r));
        const i = j(this);
        return Vt(i).has.call(i, r) || (i.add(r), ke(i, "add", r, r)), this;
      },
      set(r, i) {
        !t && !be(i) && !it(i) && (i = j(i));
        const o = j(this), { has: l, get: c } = Vt(o);
        let f = l.call(o, r);
        f || (r = j(r), f = l.call(o, r));
        const d = c.call(o, r);
        return o.set(r, i), f ? Ke(i, d) && ke(o, "set", r, i) : ke(o, "add", r, i), this;
      },
      delete(r) {
        const i = j(this), { has: o, get: l } = Vt(i);
        let c = o.call(i, r);
        c || (r = j(r), c = o.call(i, r)), l && l.call(i, r);
        const f = i.delete(r);
        return c && ke(i, "delete", r, void 0), f;
      },
      clear() {
        const r = j(this), i = r.size !== 0, o = r.clear();
        return i && ke(
          r,
          "clear",
          void 0,
          void 0
        ), o;
      }
    }
  ), [
    "keys",
    "values",
    "entries",
    Symbol.iterator
  ].forEach((r) => {
    s[r] = Fi(r, e, t);
  }), s;
}
function en(e, t) {
  const s = Ni(e, t);
  return (n, r, i) => r === "__v_isReactive" ? !e : r === "__v_isReadonly" ? e : r === "__v_raw" ? n : Reflect.get(
    B(s, r) && r in n ? s : n,
    r,
    i
  );
}
const Li = {
  get: /* @__PURE__ */ en(!1, !1)
}, Hi = {
  get: /* @__PURE__ */ en(!1, !0)
}, ji = {
  get: /* @__PURE__ */ en(!0, !1)
};
const pr = /* @__PURE__ */ new WeakMap(), gr = /* @__PURE__ */ new WeakMap(), mr = /* @__PURE__ */ new WeakMap(), Bi = /* @__PURE__ */ new WeakMap();
function Wi(e) {
  switch (e) {
    case "Object":
    case "Array":
      return 1;
    case "Map":
    case "Set":
    case "WeakMap":
    case "WeakSet":
      return 2;
    default:
      return 0;
  }
}
function Ui(e) {
  return e.__v_skip || !Object.isExtensible(e) ? 0 : Wi(pi(e));
}
function tn(e) {
  return it(e) ? e : sn(
    e,
    !1,
    Di,
    Li,
    pr
  );
}
function Vi(e) {
  return sn(
    e,
    !1,
    ki,
    Hi,
    gr
  );
}
function br(e) {
  return sn(
    e,
    !0,
    Pi,
    ji,
    mr
  );
}
function sn(e, t, s, n, r) {
  if (!Y(e) || e.__v_raw && !(t && e.__v_isReactive))
    return e;
  const i = r.get(e);
  if (i)
    return i;
  const o = Ui(e);
  if (o === 0)
    return e;
  const l = new Proxy(
    e,
    o === 2 ? n : s
  );
  return r.set(e, l), l;
}
function ht(e) {
  return it(e) ? ht(e.__v_raw) : !!(e && e.__v_isReactive);
}
function it(e) {
  return !!(e && e.__v_isReadonly);
}
function be(e) {
  return !!(e && e.__v_isShallow);
}
function nn(e) {
  return e ? !!e.__v_raw : !1;
}
function j(e) {
  const t = e && e.__v_raw;
  return t ? j(t) : e;
}
function Ki(e) {
  return !B(e, "__v_skip") && Object.isExtensible(e) && Qn(e, "__v_skip", !0), e;
}
const ne = (e) => Y(e) ? tn(e) : e, Fs = (e) => Y(e) ? br(e) : e;
function re(e) {
  return e ? e.__v_isRef === !0 : !1;
}
function ut(e) {
  return _r(e, !1);
}
function Gi(e) {
  return _r(e, !0);
}
function _r(e, t) {
  return re(e) ? e : new qi(e, t);
}
class qi {
  constructor(t, s) {
    this.dep = new Qs(), this.__v_isRef = !0, this.__v_isShallow = !1, this._rawValue = s ? t : j(t), this._value = s ? t : ne(t), this.__v_isShallow = s;
  }
  get value() {
    return this.dep.track(), this._value;
  }
  set value(t) {
    const s = this._rawValue, n = this.__v_isShallow || be(t) || it(t);
    t = n ? t : j(t), Ke(t, s) && (this._rawValue = t, this._value = n ? t : ne(t), this.dep.trigger());
  }
}
function We(e) {
  return re(e) ? e.value : e;
}
const Ji = {
  get: (e, t, s) => t === "__v_raw" ? e : We(Reflect.get(e, t, s)),
  set: (e, t, s, n) => {
    const r = e[t];
    return re(r) && !re(s) ? (r.value = s, !0) : Reflect.set(e, t, s, n);
  }
};
function vr(e) {
  return ht(e) ? e : new Proxy(e, Ji);
}
class zi {
  constructor(t, s, n) {
    this.fn = t, this.setter = s, this._value = void 0, this.dep = new Qs(this), this.__v_isRef = !0, this.deps = void 0, this.depsTail = void 0, this.flags = 16, this.globalVersion = Ot - 1, this.next = void 0, this.effect = this, this.__v_isReadonly = !s, this.isSSR = n;
  }
  /**
   * @internal
   */
  notify() {
    if (this.flags |= 16, !(this.flags & 8) && // avoid infinite self recursion
    G !== this)
      return ir(this, !0), !0;
  }
  get value() {
    const t = this.dep.track();
    return ar(this), t && (t.version = this.dep.version), this._value;
  }
  set value(t) {
    this.setter && this.setter(t);
  }
}
function Yi(e, t, s = !1) {
  let n, r;
  return F(e) ? n = e : (n = e.get, r = e.set), new zi(n, r, s);
}
const Gt = {}, Zt = /* @__PURE__ */ new WeakMap();
let st;
function Xi(e, t = !1, s = st) {
  if (s) {
    let n = Zt.get(s);
    n || Zt.set(s, n = []), n.push(e);
  }
}
function Zi(e, t, s = q) {
  const { immediate: n, deep: r, once: i, scheduler: o, augmentJob: l, call: c } = s, f = (D) => r ? D : be(D) || r === !1 || r === 0 ? Ue(D, 1) : Ue(D);
  let d, p, g, w, R = !1, I = !1;
  if (re(e) ? (p = () => e.value, R = be(e)) : ht(e) ? (p = () => f(e), R = !0) : k(e) ? (I = !0, R = e.some((D) => ht(D) || be(D)), p = () => e.map((D) => {
    if (re(D))
      return D.value;
    if (ht(D))
      return f(D);
    if (F(D))
      return c ? c(D, 2) : D();
  })) : F(e) ? t ? p = c ? () => c(e, 2) : e : p = () => {
    if (g) {
      ze();
      try {
        g();
      } finally {
        Ye();
      }
    }
    const D = st;
    st = d;
    try {
      return c ? c(e, 3, [w]) : e(w);
    } finally {
      st = D;
    }
  } : p = Oe, t && r) {
    const D = p, ee = r === !0 ? 1 / 0 : r;
    p = () => Ue(D(), ee);
  }
  const U = Ii(), L = () => {
    d.stop(), U && U.active && Js(U.effects, d);
  };
  if (i && t) {
    const D = t;
    t = (...ee) => {
      D(...ee), L();
    };
  }
  let X = I ? new Array(e.length).fill(Gt) : Gt;
  const Z = (D) => {
    if (!(!(d.flags & 1) || !d.dirty && !D))
      if (t) {
        const ee = d.run();
        if (r || R || (I ? ee.some((Le, Se) => Ke(Le, X[Se])) : Ke(ee, X))) {
          g && g();
          const Le = st;
          st = d;
          try {
            const Se = [
              ee,
              // pass undefined as the old value when it's changed for the first time
              X === Gt ? void 0 : I && X[0] === Gt ? [] : X,
              w
            ];
            c ? c(t, 3, Se) : (
              // @ts-expect-error
              t(...Se)
            ), X = ee;
          } finally {
            st = Le;
          }
        }
      } else
        d.run();
  };
  return l && l(Z), d = new nr(p), d.scheduler = o ? () => o(Z, !1) : Z, w = (D) => Xi(D, !1, d), g = d.onStop = () => {
    const D = Zt.get(d);
    if (D) {
      if (c)
        c(D, 4);
      else
        for (const ee of D) ee();
      Zt.delete(d);
    }
  }, t ? n ? Z(!0) : X = d.run() : o ? o(Z.bind(null, !0), !0) : d.run(), L.pause = d.pause.bind(d), L.resume = d.resume.bind(d), L.stop = L, L;
}
function Ue(e, t = 1 / 0, s) {
  if (t <= 0 || !Y(e) || e.__v_skip || (s = s || /* @__PURE__ */ new Set(), s.has(e)))
    return e;
  if (s.add(e), t--, re(e))
    Ue(e.value, t, s);
  else if (k(e))
    for (let n = 0; n < e.length; n++)
      Ue(e[n], t, s);
  else if (Jn(e) || dt(e))
    e.forEach((n) => {
      Ue(n, t, s);
    });
  else if (Xn(e)) {
    for (const n in e)
      Ue(e[n], t, s);
    for (const n of Object.getOwnPropertySymbols(e))
      Object.prototype.propertyIsEnumerable.call(e, n) && Ue(e[n], t, s);
  }
  return e;
}
/**
* @vue/runtime-core v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
function Nt(e, t, s, n) {
  try {
    return n ? e(...n) : e();
  } catch (r) {
    fs(r, t, s);
  }
}
function Re(e, t, s, n) {
  if (F(e)) {
    const r = Nt(e, t, s, n);
    return r && zn(r) && r.catch((i) => {
      fs(i, t, s);
    }), r;
  }
  if (k(e)) {
    const r = [];
    for (let i = 0; i < e.length; i++)
      r.push(Re(e[i], t, s, n));
    return r;
  }
}
function fs(e, t, s, n = !0) {
  const r = t ? t.vnode : null, { errorHandler: i, throwUnhandledErrorInProduction: o } = t && t.appContext.config || q;
  if (t) {
    let l = t.parent;
    const c = t.proxy, f = `https://vuejs.org/error-reference/#runtime-${s}`;
    for (; l; ) {
      const d = l.ec;
      if (d) {
        for (let p = 0; p < d.length; p++)
          if (d[p](e, c, f) === !1)
            return;
      }
      l = l.parent;
    }
    if (i) {
      ze(), Nt(i, null, 10, [
        e,
        c,
        f
      ]), Ye();
      return;
    }
  }
  Qi(e, s, r, n, o);
}
function Qi(e, t, s, n = !0, r = !1) {
  if (r)
    throw e;
  console.error(e);
}
const ae = [];
let Ee = -1;
const pt = [];
let je = null, ct = 0;
const wr = /* @__PURE__ */ Promise.resolve();
let Qt = null;
function yr(e) {
  const t = Qt || wr;
  return e ? t.then(this ? e.bind(this) : e) : t;
}
function eo(e) {
  let t = Ee + 1, s = ae.length;
  for (; t < s; ) {
    const n = t + s >>> 1, r = ae[n], i = Dt(r);
    i < e || i === e && r.flags & 2 ? t = n + 1 : s = n;
  }
  return t;
}
function rn(e) {
  if (!(e.flags & 1)) {
    const t = Dt(e), s = ae[ae.length - 1];
    !s || // fast path when the job id is larger than the tail
    !(e.flags & 2) && t >= Dt(s) ? ae.push(e) : ae.splice(eo(t), 0, e), e.flags |= 1, Sr();
  }
}
function Sr() {
  Qt || (Qt = wr.then(Ar));
}
function to(e) {
  k(e) ? pt.push(...e) : je && e.id === -1 ? je.splice(ct + 1, 0, e) : e.flags & 1 || (pt.push(e), e.flags |= 1), Sr();
}
function wn(e, t, s = Ee + 1) {
  for (; s < ae.length; s++) {
    const n = ae[s];
    if (n && n.flags & 2) {
      if (e && n.id !== e.uid)
        continue;
      ae.splice(s, 1), s--, n.flags & 4 && (n.flags &= -2), n(), n.flags & 4 || (n.flags &= -2);
    }
  }
}
function xr(e) {
  if (pt.length) {
    const t = [...new Set(pt)].sort(
      (s, n) => Dt(s) - Dt(n)
    );
    if (pt.length = 0, je) {
      je.push(...t);
      return;
    }
    for (je = t, ct = 0; ct < je.length; ct++) {
      const s = je[ct];
      s.flags & 4 && (s.flags &= -2), s.flags & 8 || s(), s.flags &= -2;
    }
    je = null, ct = 0;
  }
}
const Dt = (e) => e.id == null ? e.flags & 2 ? -1 : 1 / 0 : e.id;
function Ar(e) {
  try {
    for (Ee = 0; Ee < ae.length; Ee++) {
      const t = ae[Ee];
      t && !(t.flags & 8) && (t.flags & 4 && (t.flags &= -2), Nt(
        t,
        t.i,
        t.i ? 15 : 14
      ), t.flags & 4 || (t.flags &= -2));
    }
  } finally {
    for (; Ee < ae.length; Ee++) {
      const t = ae[Ee];
      t && (t.flags &= -2);
    }
    Ee = -1, ae.length = 0, xr(), Qt = null, (ae.length || pt.length) && Ar();
  }
}
let Me = null, Ir = null;
function es(e) {
  const t = Me;
  return Me = e, Ir = e && e.type.__scopeId || null, t;
}
function so(e, t = Me, s) {
  if (!t || e._n)
    return e;
  const n = (...r) => {
    n._d && Tn(-1);
    const i = es(t);
    let o;
    try {
      o = e(...r);
    } finally {
      es(i), n._d && Tn(1);
    }
    return o;
  };
  return n._n = !0, n._c = !0, n._d = !0, n;
}
function et(e, t, s, n) {
  const r = e.dirs, i = t && t.dirs;
  for (let o = 0; o < r.length; o++) {
    const l = r[o];
    i && (l.oldValue = i[o].value);
    let c = l.dir[n];
    c && (ze(), Re(c, s, 8, [
      e.el,
      l,
      e,
      t
    ]), Ye());
  }
}
const no = Symbol("_vte"), ro = (e) => e.__isTeleport;
function on(e, t) {
  e.shapeFlag & 6 && e.component ? (e.transition = t, on(e.component.subTree, t)) : e.shapeFlag & 128 ? (e.ssContent.transition = t.clone(e.ssContent), e.ssFallback.transition = t.clone(e.ssFallback)) : e.transition = t;
}
/*! #__NO_SIDE_EFFECTS__ */
// @__NO_SIDE_EFFECTS__
function Fe(e, t) {
  return F(e) ? (
    // #8236: extend call and options.name access are considered side-effects
    // by Rollup, so we have to wrap it in a pure-annotated IIFE.
    ie({ name: e.name }, t, { setup: e })
  ) : e;
}
function Cr(e) {
  e.ids = [e.ids[0] + e.ids[2]++ + "-", 0, 0];
}
function ts(e, t, s, n, r = !1) {
  if (k(e)) {
    e.forEach(
      (R, I) => ts(
        R,
        t && (k(t) ? t[I] : t),
        s,
        n,
        r
      )
    );
    return;
  }
  if (Et(n) && !r) {
    n.shapeFlag & 512 && n.type.__asyncResolved && n.component.subTree.component && ts(e, t, s, n.component.subTree);
    return;
  }
  const i = n.shapeFlag & 4 ? un(n.component) : n.el, o = r ? null : i, { i: l, r: c } = e, f = t && t.r, d = l.refs === q ? l.refs = {} : l.refs, p = l.setupState, g = j(p), w = p === q ? () => !1 : (R) => B(g, R);
  if (f != null && f !== c && (Q(f) ? (d[f] = null, w(f) && (p[f] = null)) : re(f) && (f.value = null)), F(c))
    Nt(c, l, 12, [o, d]);
  else {
    const R = Q(c), I = re(c);
    if (R || I) {
      const U = () => {
        if (e.f) {
          const L = R ? w(c) ? p[c] : d[c] : c.value;
          r ? k(L) && Js(L, i) : k(L) ? L.includes(i) || L.push(i) : R ? (d[c] = [i], w(c) && (p[c] = d[c])) : (c.value = [i], e.k && (d[e.k] = c.value));
        } else R ? (d[c] = o, w(c) && (p[c] = o)) : I && (c.value = o, e.k && (d[e.k] = o));
      };
      o ? (U.id = -1, he(U, s)) : U();
    }
  }
}
cs().requestIdleCallback;
cs().cancelIdleCallback;
const Et = (e) => !!e.type.__asyncLoader, $r = (e) => e.type.__isKeepAlive;
function io(e, t) {
  Er(e, "a", t);
}
function oo(e, t) {
  Er(e, "da", t);
}
function Er(e, t, s = ce) {
  const n = e.__wdc || (e.__wdc = () => {
    let r = s;
    for (; r; ) {
      if (r.isDeactivated)
        return;
      r = r.parent;
    }
    return e();
  });
  if (ds(t, n, s), s) {
    let r = s.parent;
    for (; r && r.parent; )
      $r(r.parent.vnode) && lo(n, t, s, r), r = r.parent;
  }
}
function lo(e, t, s, n) {
  const r = ds(
    t,
    e,
    n,
    !0
    /* prepend */
  );
  Mr(() => {
    Js(n[t], r);
  }, s);
}
function ds(e, t, s = ce, n = !1) {
  if (s) {
    const r = s[e] || (s[e] = []), i = t.__weh || (t.__weh = (...o) => {
      ze();
      const l = Lt(s), c = Re(t, s, e, o);
      return l(), Ye(), c;
    });
    return n ? r.unshift(i) : r.push(i), i;
  }
}
const Ne = (e) => (t, s = ce) => {
  (!kt || e === "sp") && ds(e, (...n) => t(...n), s);
}, ao = Ne("bm"), Tr = Ne("m"), co = Ne(
  "bu"
), uo = Ne("u"), ln = Ne(
  "bum"
), Mr = Ne("um"), fo = Ne(
  "sp"
), ho = Ne("rtg"), po = Ne("rtc");
function Or(e, t = ce) {
  ds("ec", e, t);
}
const go = Symbol.for("v-ndc");
function _e(e, t, s, n) {
  let r;
  const i = s, o = k(e);
  if (o || Q(e)) {
    const l = o && ht(e);
    let c = !1;
    l && (c = !be(e), e = us(e)), r = new Array(e.length);
    for (let f = 0, d = e.length; f < d; f++)
      r[f] = t(
        c ? ne(e[f]) : e[f],
        f,
        void 0,
        i
      );
  } else if (typeof e == "number") {
    r = new Array(e);
    for (let l = 0; l < e; l++)
      r[l] = t(l + 1, l, void 0, i);
  } else if (Y(e))
    if (e[Symbol.iterator])
      r = Array.from(
        e,
        (l, c) => t(l, c, void 0, i)
      );
    else {
      const l = Object.keys(e);
      r = new Array(l.length);
      for (let c = 0, f = l.length; c < f; c++) {
        const d = l[c];
        r[c] = t(e[d], d, c, i);
      }
    }
  else
    r = [];
  return r;
}
const Ns = (e) => e ? Qr(e) ? un(e) : Ns(e.parent) : null, Tt = (
  // Move PURE marker to new line to workaround compiler discarding it
  // due to type annotation
  /* @__PURE__ */ ie(/* @__PURE__ */ Object.create(null), {
    $: (e) => e,
    $el: (e) => e.vnode.el,
    $data: (e) => e.data,
    $props: (e) => e.props,
    $attrs: (e) => e.attrs,
    $slots: (e) => e.slots,
    $refs: (e) => e.refs,
    $parent: (e) => Ns(e.parent),
    $root: (e) => Ns(e.root),
    $host: (e) => e.ce,
    $emit: (e) => e.emit,
    $options: (e) => Dr(e),
    $forceUpdate: (e) => e.f || (e.f = () => {
      rn(e.update);
    }),
    $nextTick: (e) => e.n || (e.n = yr.bind(e.proxy)),
    $watch: (e) => No.bind(e)
  })
), As = (e, t) => e !== q && !e.__isScriptSetup && B(e, t), mo = {
  get({ _: e }, t) {
    if (t === "__v_skip")
      return !0;
    const { ctx: s, setupState: n, data: r, props: i, accessCache: o, type: l, appContext: c } = e;
    let f;
    if (t[0] !== "$") {
      const w = o[t];
      if (w !== void 0)
        switch (w) {
          case 1:
            return n[t];
          case 2:
            return r[t];
          case 4:
            return s[t];
          case 3:
            return i[t];
        }
      else {
        if (As(n, t))
          return o[t] = 1, n[t];
        if (r !== q && B(r, t))
          return o[t] = 2, r[t];
        if (
          // only cache other properties when instance has declared (thus stable)
          // props
          (f = e.propsOptions[0]) && B(f, t)
        )
          return o[t] = 3, i[t];
        if (s !== q && B(s, t))
          return o[t] = 4, s[t];
        Ls && (o[t] = 0);
      }
    }
    const d = Tt[t];
    let p, g;
    if (d)
      return t === "$attrs" && se(e.attrs, "get", ""), d(e);
    if (
      // css module (injected by vue-loader)
      (p = l.__cssModules) && (p = p[t])
    )
      return p;
    if (s !== q && B(s, t))
      return o[t] = 4, s[t];
    if (
      // global properties
      g = c.config.globalProperties, B(g, t)
    )
      return g[t];
  },
  set({ _: e }, t, s) {
    const { data: n, setupState: r, ctx: i } = e;
    return As(r, t) ? (r[t] = s, !0) : n !== q && B(n, t) ? (n[t] = s, !0) : B(e.props, t) || t[0] === "$" && t.slice(1) in e ? !1 : (i[t] = s, !0);
  },
  has({
    _: { data: e, setupState: t, accessCache: s, ctx: n, appContext: r, propsOptions: i }
  }, o) {
    let l;
    return !!s[o] || e !== q && B(e, o) || As(t, o) || (l = i[0]) && B(l, o) || B(n, o) || B(Tt, o) || B(r.config.globalProperties, o);
  },
  defineProperty(e, t, s) {
    return s.get != null ? e._.accessCache[t] = 0 : B(s, "value") && this.set(e, t, s.value, null), Reflect.defineProperty(e, t, s);
  }
};
function yn(e) {
  return k(e) ? e.reduce(
    (t, s) => (t[s] = null, t),
    {}
  ) : e;
}
let Ls = !0;
function bo(e) {
  const t = Dr(e), s = e.proxy, n = e.ctx;
  Ls = !1, t.beforeCreate && Sn(t.beforeCreate, e, "bc");
  const {
    // state
    data: r,
    computed: i,
    methods: o,
    watch: l,
    provide: c,
    inject: f,
    // lifecycle
    created: d,
    beforeMount: p,
    mounted: g,
    beforeUpdate: w,
    updated: R,
    activated: I,
    deactivated: U,
    beforeDestroy: L,
    beforeUnmount: X,
    destroyed: Z,
    unmounted: D,
    render: ee,
    renderTracked: Le,
    renderTriggered: Se,
    errorCaptured: He,
    serverPrefetch: Ht,
    // public API
    expose: Xe,
    inheritAttrs: bt,
    // assets
    components: jt,
    directives: Bt,
    filters: ms
  } = t;
  if (f && _o(f, n, null), o)
    for (const z in o) {
      const V = o[z];
      F(V) && (n[z] = V.bind(s));
    }
  if (r) {
    const z = r.call(s, s);
    Y(z) && (e.data = tn(z));
  }
  if (Ls = !0, i)
    for (const z in i) {
      const V = i[z], Ze = F(V) ? V.bind(s, s) : F(V.get) ? V.get.bind(s, s) : Oe, Wt = !F(V) && F(V.set) ? V.set.bind(s) : Oe, Qe = rt({
        get: Ze,
        set: Wt
      });
      Object.defineProperty(n, z, {
        enumerable: !0,
        configurable: !0,
        get: () => Qe.value,
        set: (xe) => Qe.value = xe
      });
    }
  if (l)
    for (const z in l)
      Rr(l[z], n, s, z);
  if (c) {
    const z = F(c) ? c.call(s) : c;
    Reflect.ownKeys(z).forEach((V) => {
      Ao(V, z[V]);
    });
  }
  d && Sn(d, e, "c");
  function oe(z, V) {
    k(V) ? V.forEach((Ze) => z(Ze.bind(s))) : V && z(V.bind(s));
  }
  if (oe(ao, p), oe(Tr, g), oe(co, w), oe(uo, R), oe(io, I), oe(oo, U), oe(Or, He), oe(po, Le), oe(ho, Se), oe(ln, X), oe(Mr, D), oe(fo, Ht), k(Xe))
    if (Xe.length) {
      const z = e.exposed || (e.exposed = {});
      Xe.forEach((V) => {
        Object.defineProperty(z, V, {
          get: () => s[V],
          set: (Ze) => s[V] = Ze
        });
      });
    } else e.exposed || (e.exposed = {});
  ee && e.render === Oe && (e.render = ee), bt != null && (e.inheritAttrs = bt), jt && (e.components = jt), Bt && (e.directives = Bt), Ht && Cr(e);
}
function _o(e, t, s = Oe) {
  k(e) && (e = Hs(e));
  for (const n in e) {
    const r = e[n];
    let i;
    Y(r) ? "default" in r ? i = Jt(
      r.from || n,
      r.default,
      !0
    ) : i = Jt(r.from || n) : i = Jt(r), re(i) ? Object.defineProperty(t, n, {
      enumerable: !0,
      configurable: !0,
      get: () => i.value,
      set: (o) => i.value = o
    }) : t[n] = i;
  }
}
function Sn(e, t, s) {
  Re(
    k(e) ? e.map((n) => n.bind(t.proxy)) : e.bind(t.proxy),
    t,
    s
  );
}
function Rr(e, t, s, n) {
  let r = n.includes(".") ? qr(s, n) : () => s[n];
  if (Q(e)) {
    const i = t[e];
    F(i) && zt(r, i);
  } else if (F(e))
    zt(r, e.bind(s));
  else if (Y(e))
    if (k(e))
      e.forEach((i) => Rr(i, t, s, n));
    else {
      const i = F(e.handler) ? e.handler.bind(s) : t[e.handler];
      F(i) && zt(r, i, e);
    }
}
function Dr(e) {
  const t = e.type, { mixins: s, extends: n } = t, {
    mixins: r,
    optionsCache: i,
    config: { optionMergeStrategies: o }
  } = e.appContext, l = i.get(t);
  let c;
  return l ? c = l : !r.length && !s && !n ? c = t : (c = {}, r.length && r.forEach(
    (f) => ss(c, f, o, !0)
  ), ss(c, t, o)), Y(t) && i.set(t, c), c;
}
function ss(e, t, s, n = !1) {
  const { mixins: r, extends: i } = t;
  i && ss(e, i, s, !0), r && r.forEach(
    (o) => ss(e, o, s, !0)
  );
  for (const o in t)
    if (!(n && o === "expose")) {
      const l = vo[o] || s && s[o];
      e[o] = l ? l(e[o], t[o]) : t[o];
    }
  return e;
}
const vo = {
  data: xn,
  props: An,
  emits: An,
  // objects
  methods: xt,
  computed: xt,
  // lifecycle
  beforeCreate: le,
  created: le,
  beforeMount: le,
  mounted: le,
  beforeUpdate: le,
  updated: le,
  beforeDestroy: le,
  beforeUnmount: le,
  destroyed: le,
  unmounted: le,
  activated: le,
  deactivated: le,
  errorCaptured: le,
  serverPrefetch: le,
  // assets
  components: xt,
  directives: xt,
  // watch
  watch: yo,
  // provide / inject
  provide: xn,
  inject: wo
};
function xn(e, t) {
  return t ? e ? function() {
    return ie(
      F(e) ? e.call(this, this) : e,
      F(t) ? t.call(this, this) : t
    );
  } : t : e;
}
function wo(e, t) {
  return xt(Hs(e), Hs(t));
}
function Hs(e) {
  if (k(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++)
      t[e[s]] = e[s];
    return t;
  }
  return e;
}
function le(e, t) {
  return e ? [...new Set([].concat(e, t))] : t;
}
function xt(e, t) {
  return e ? ie(/* @__PURE__ */ Object.create(null), e, t) : t;
}
function An(e, t) {
  return e ? k(e) && k(t) ? [.../* @__PURE__ */ new Set([...e, ...t])] : ie(
    /* @__PURE__ */ Object.create(null),
    yn(e),
    yn(t ?? {})
  ) : t;
}
function yo(e, t) {
  if (!e) return t;
  if (!t) return e;
  const s = ie(/* @__PURE__ */ Object.create(null), e);
  for (const n in t)
    s[n] = le(e[n], t[n]);
  return s;
}
function Pr() {
  return {
    app: null,
    config: {
      isNativeTag: di,
      performance: !1,
      globalProperties: {},
      optionMergeStrategies: {},
      errorHandler: void 0,
      warnHandler: void 0,
      compilerOptions: {}
    },
    mixins: [],
    components: {},
    directives: {},
    provides: /* @__PURE__ */ Object.create(null),
    optionsCache: /* @__PURE__ */ new WeakMap(),
    propsCache: /* @__PURE__ */ new WeakMap(),
    emitsCache: /* @__PURE__ */ new WeakMap()
  };
}
let So = 0;
function xo(e, t) {
  return function(n, r = null) {
    F(n) || (n = ie({}, n)), r != null && !Y(r) && (r = null);
    const i = Pr(), o = /* @__PURE__ */ new WeakSet(), l = [];
    let c = !1;
    const f = i.app = {
      _uid: So++,
      _component: n,
      _props: r,
      _container: null,
      _context: i,
      _instance: null,
      version: nl,
      get config() {
        return i.config;
      },
      set config(d) {
      },
      use(d, ...p) {
        return o.has(d) || (d && F(d.install) ? (o.add(d), d.install(f, ...p)) : F(d) && (o.add(d), d(f, ...p))), f;
      },
      mixin(d) {
        return i.mixins.includes(d) || i.mixins.push(d), f;
      },
      component(d, p) {
        return p ? (i.components[d] = p, f) : i.components[d];
      },
      directive(d, p) {
        return p ? (i.directives[d] = p, f) : i.directives[d];
      },
      mount(d, p, g) {
        if (!c) {
          const w = f._ceVNode || ye(n, r);
          return w.appContext = i, g === !0 ? g = "svg" : g === !1 && (g = void 0), e(w, d, g), c = !0, f._container = d, d.__vue_app__ = f, un(w.component);
        }
      },
      onUnmount(d) {
        l.push(d);
      },
      unmount() {
        c && (Re(
          l,
          f._instance,
          16
        ), e(null, f._container), delete f._container.__vue_app__);
      },
      provide(d, p) {
        return i.provides[d] = p, f;
      },
      runWithContext(d) {
        const p = gt;
        gt = f;
        try {
          return d();
        } finally {
          gt = p;
        }
      }
    };
    return f;
  };
}
let gt = null;
function Ao(e, t) {
  if (ce) {
    let s = ce.provides;
    const n = ce.parent && ce.parent.provides;
    n === s && (s = ce.provides = Object.create(n)), s[e] = t;
  }
}
function Jt(e, t, s = !1) {
  const n = ce || Me;
  if (n || gt) {
    const r = gt ? gt._context.provides : n ? n.parent == null ? n.vnode.appContext && n.vnode.appContext.provides : n.parent.provides : void 0;
    if (r && e in r)
      return r[e];
    if (arguments.length > 1)
      return s && F(t) ? t.call(n && n.proxy) : t;
  }
}
const kr = {}, Fr = () => Object.create(kr), Nr = (e) => Object.getPrototypeOf(e) === kr;
function Io(e, t, s, n = !1) {
  const r = {}, i = Fr();
  e.propsDefaults = /* @__PURE__ */ Object.create(null), Lr(e, t, r, i);
  for (const o in e.propsOptions[0])
    o in r || (r[o] = void 0);
  s ? e.props = n ? r : Vi(r) : e.type.props ? e.props = r : e.props = i, e.attrs = i;
}
function Co(e, t, s, n) {
  const {
    props: r,
    attrs: i,
    vnode: { patchFlag: o }
  } = e, l = j(r), [c] = e.propsOptions;
  let f = !1;
  if (
    // always force full diff in dev
    // - #1942 if hmr is enabled with sfc component
    // - vite#872 non-sfc component used by sfc component
    (n || o > 0) && !(o & 16)
  ) {
    if (o & 8) {
      const d = e.vnode.dynamicProps;
      for (let p = 0; p < d.length; p++) {
        let g = d[p];
        if (hs(e.emitsOptions, g))
          continue;
        const w = t[g];
        if (c)
          if (B(i, g))
            w !== i[g] && (i[g] = w, f = !0);
          else {
            const R = Ge(g);
            r[R] = js(
              c,
              l,
              R,
              w,
              e,
              !1
            );
          }
        else
          w !== i[g] && (i[g] = w, f = !0);
      }
    }
  } else {
    Lr(e, t, r, i) && (f = !0);
    let d;
    for (const p in l)
      (!t || // for camelCase
      !B(t, p) && // it's possible the original props was passed in as kebab-case
      // and converted to camelCase (#955)
      ((d = lt(p)) === p || !B(t, d))) && (c ? s && // for camelCase
      (s[p] !== void 0 || // for kebab-case
      s[d] !== void 0) && (r[p] = js(
        c,
        l,
        p,
        void 0,
        e,
        !0
      )) : delete r[p]);
    if (i !== l)
      for (const p in i)
        (!t || !B(t, p)) && (delete i[p], f = !0);
  }
  f && ke(e.attrs, "set", "");
}
function Lr(e, t, s, n) {
  const [r, i] = e.propsOptions;
  let o = !1, l;
  if (t)
    for (let c in t) {
      if (It(c))
        continue;
      const f = t[c];
      let d;
      r && B(r, d = Ge(c)) ? !i || !i.includes(d) ? s[d] = f : (l || (l = {}))[d] = f : hs(e.emitsOptions, c) || (!(c in n) || f !== n[c]) && (n[c] = f, o = !0);
    }
  if (i) {
    const c = j(s), f = l || q;
    for (let d = 0; d < i.length; d++) {
      const p = i[d];
      s[p] = js(
        r,
        c,
        p,
        f[p],
        e,
        !B(f, p)
      );
    }
  }
  return o;
}
function js(e, t, s, n, r, i) {
  const o = e[s];
  if (o != null) {
    const l = B(o, "default");
    if (l && n === void 0) {
      const c = o.default;
      if (o.type !== Function && !o.skipFactory && F(c)) {
        const { propsDefaults: f } = r;
        if (s in f)
          n = f[s];
        else {
          const d = Lt(r);
          n = f[s] = c.call(
            null,
            t
          ), d();
        }
      } else
        n = c;
      r.ce && r.ce._setProp(s, n);
    }
    o[
      0
      /* shouldCast */
    ] && (i && !l ? n = !1 : o[
      1
      /* shouldCastTrue */
    ] && (n === "" || n === lt(s)) && (n = !0));
  }
  return n;
}
const $o = /* @__PURE__ */ new WeakMap();
function Hr(e, t, s = !1) {
  const n = s ? $o : t.propsCache, r = n.get(e);
  if (r)
    return r;
  const i = e.props, o = {}, l = [];
  let c = !1;
  if (!F(e)) {
    const d = (p) => {
      c = !0;
      const [g, w] = Hr(p, t, !0);
      ie(o, g), w && l.push(...w);
    };
    !s && t.mixins.length && t.mixins.forEach(d), e.extends && d(e.extends), e.mixins && e.mixins.forEach(d);
  }
  if (!i && !c)
    return Y(e) && n.set(e, ft), ft;
  if (k(i))
    for (let d = 0; d < i.length; d++) {
      const p = Ge(i[d]);
      In(p) && (o[p] = q);
    }
  else if (i)
    for (const d in i) {
      const p = Ge(d);
      if (In(p)) {
        const g = i[d], w = o[p] = k(g) || F(g) ? { type: g } : ie({}, g), R = w.type;
        let I = !1, U = !0;
        if (k(R))
          for (let L = 0; L < R.length; ++L) {
            const X = R[L], Z = F(X) && X.name;
            if (Z === "Boolean") {
              I = !0;
              break;
            } else Z === "String" && (U = !1);
          }
        else
          I = F(R) && R.name === "Boolean";
        w[
          0
          /* shouldCast */
        ] = I, w[
          1
          /* shouldCastTrue */
        ] = U, (I || B(w, "default")) && l.push(p);
      }
    }
  const f = [o, l];
  return Y(e) && n.set(e, f), f;
}
function In(e) {
  return e[0] !== "$" && !It(e);
}
const jr = (e) => e[0] === "_" || e === "$stable", an = (e) => k(e) ? e.map(Te) : [Te(e)], Eo = (e, t, s) => {
  if (t._n)
    return t;
  const n = so((...r) => an(t(...r)), s);
  return n._c = !1, n;
}, Br = (e, t, s) => {
  const n = e._ctx;
  for (const r in e) {
    if (jr(r)) continue;
    const i = e[r];
    if (F(i))
      t[r] = Eo(r, i, n);
    else if (i != null) {
      const o = an(i);
      t[r] = () => o;
    }
  }
}, Wr = (e, t) => {
  const s = an(t);
  e.slots.default = () => s;
}, Ur = (e, t, s) => {
  for (const n in t)
    (s || n !== "_") && (e[n] = t[n]);
}, To = (e, t, s) => {
  const n = e.slots = Fr();
  if (e.vnode.shapeFlag & 32) {
    const r = t._;
    r ? (Ur(n, t, s), s && Qn(n, "_", r, !0)) : Br(t, n);
  } else t && Wr(e, t);
}, Mo = (e, t, s) => {
  const { vnode: n, slots: r } = e;
  let i = !0, o = q;
  if (n.shapeFlag & 32) {
    const l = t._;
    l ? s && l === 1 ? i = !1 : Ur(r, t, s) : (i = !t.$stable, Br(t, r)), o = t;
  } else t && (Wr(e, t), o = { default: 1 });
  if (i)
    for (const l in r)
      !jr(l) && o[l] == null && delete r[l];
}, he = Vo;
function Oo(e) {
  return Ro(e);
}
function Ro(e, t) {
  const s = cs();
  s.__VUE__ = !0;
  const {
    insert: n,
    remove: r,
    patchProp: i,
    createElement: o,
    createText: l,
    createComment: c,
    setText: f,
    setElementText: d,
    parentNode: p,
    nextSibling: g,
    setScopeId: w = Oe,
    insertStaticContent: R
  } = e, I = (a, u, h, _ = null, m = null, b = null, x = void 0, S = null, y = !!u.dynamicChildren) => {
    if (a === u)
      return;
    a && !St(a, u) && (_ = Ut(a), xe(a, m, b, !0), a = null), u.patchFlag === -2 && (y = !1, u.dynamicChildren = null);
    const { type: v, ref: T, shapeFlag: A } = u;
    switch (v) {
      case ps:
        U(a, u, h, _);
        break;
      case ot:
        L(a, u, h, _);
        break;
      case Cs:
        a == null && X(u, h, _, x);
        break;
      case J:
        jt(
          a,
          u,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        break;
      default:
        A & 1 ? ee(
          a,
          u,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        ) : A & 6 ? Bt(
          a,
          u,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        ) : (A & 64 || A & 128) && v.process(
          a,
          u,
          h,
          _,
          m,
          b,
          x,
          S,
          y,
          vt
        );
    }
    T != null && m && ts(T, a && a.ref, b, u || a, !u);
  }, U = (a, u, h, _) => {
    if (a == null)
      n(
        u.el = l(u.children),
        h,
        _
      );
    else {
      const m = u.el = a.el;
      u.children !== a.children && f(m, u.children);
    }
  }, L = (a, u, h, _) => {
    a == null ? n(
      u.el = c(u.children || ""),
      h,
      _
    ) : u.el = a.el;
  }, X = (a, u, h, _) => {
    [a.el, a.anchor] = R(
      a.children,
      u,
      h,
      _,
      a.el,
      a.anchor
    );
  }, Z = ({ el: a, anchor: u }, h, _) => {
    let m;
    for (; a && a !== u; )
      m = g(a), n(a, h, _), a = m;
    n(u, h, _);
  }, D = ({ el: a, anchor: u }) => {
    let h;
    for (; a && a !== u; )
      h = g(a), r(a), a = h;
    r(u);
  }, ee = (a, u, h, _, m, b, x, S, y) => {
    u.type === "svg" ? x = "svg" : u.type === "math" && (x = "mathml"), a == null ? Le(
      u,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ) : Ht(
      a,
      u,
      m,
      b,
      x,
      S,
      y
    );
  }, Le = (a, u, h, _, m, b, x, S) => {
    let y, v;
    const { props: T, shapeFlag: A, transition: E, dirs: P } = a;
    if (y = a.el = o(
      a.type,
      b,
      T && T.is,
      T
    ), A & 8 ? d(y, a.children) : A & 16 && He(
      a.children,
      y,
      null,
      _,
      m,
      Is(a, b),
      x,
      S
    ), P && et(a, null, _, "created"), Se(y, a, a.scopeId, x, _), T) {
      for (const K in T)
        K !== "value" && !It(K) && i(y, K, null, T[K], b, _);
      "value" in T && i(y, "value", null, T.value, b), (v = T.onVnodeBeforeMount) && $e(v, _, a);
    }
    P && et(a, null, _, "beforeMount");
    const H = Do(m, E);
    H && E.beforeEnter(y), n(y, u, h), ((v = T && T.onVnodeMounted) || H || P) && he(() => {
      v && $e(v, _, a), H && E.enter(y), P && et(a, null, _, "mounted");
    }, m);
  }, Se = (a, u, h, _, m) => {
    if (h && w(a, h), _)
      for (let b = 0; b < _.length; b++)
        w(a, _[b]);
    if (m) {
      let b = m.subTree;
      if (u === b || zr(b.type) && (b.ssContent === u || b.ssFallback === u)) {
        const x = m.vnode;
        Se(
          a,
          x,
          x.scopeId,
          x.slotScopeIds,
          m.parent
        );
      }
    }
  }, He = (a, u, h, _, m, b, x, S, y = 0) => {
    for (let v = y; v < a.length; v++) {
      const T = a[v] = S ? Be(a[v]) : Te(a[v]);
      I(
        null,
        T,
        u,
        h,
        _,
        m,
        b,
        x,
        S
      );
    }
  }, Ht = (a, u, h, _, m, b, x) => {
    const S = u.el = a.el;
    let { patchFlag: y, dynamicChildren: v, dirs: T } = u;
    y |= a.patchFlag & 16;
    const A = a.props || q, E = u.props || q;
    let P;
    if (h && tt(h, !1), (P = E.onVnodeBeforeUpdate) && $e(P, h, u, a), T && et(u, a, h, "beforeUpdate"), h && tt(h, !0), (A.innerHTML && E.innerHTML == null || A.textContent && E.textContent == null) && d(S, ""), v ? Xe(
      a.dynamicChildren,
      v,
      S,
      h,
      _,
      Is(u, m),
      b
    ) : x || V(
      a,
      u,
      S,
      null,
      h,
      _,
      Is(u, m),
      b,
      !1
    ), y > 0) {
      if (y & 16)
        bt(S, A, E, h, m);
      else if (y & 2 && A.class !== E.class && i(S, "class", null, E.class, m), y & 4 && i(S, "style", A.style, E.style, m), y & 8) {
        const H = u.dynamicProps;
        for (let K = 0; K < H.length; K++) {
          const W = H[K], fe = A[W], ue = E[W];
          (ue !== fe || W === "value") && i(S, W, fe, ue, m, h);
        }
      }
      y & 1 && a.children !== u.children && d(S, u.children);
    } else !x && v == null && bt(S, A, E, h, m);
    ((P = E.onVnodeUpdated) || T) && he(() => {
      P && $e(P, h, u, a), T && et(u, a, h, "updated");
    }, _);
  }, Xe = (a, u, h, _, m, b, x) => {
    for (let S = 0; S < u.length; S++) {
      const y = a[S], v = u[S], T = (
        // oldVNode may be an errored async setup() component inside Suspense
        // which will not have a mounted element
        y.el && // - In the case of a Fragment, we need to provide the actual parent
        // of the Fragment itself so it can move its children.
        (y.type === J || // - In the case of different nodes, there is going to be a replacement
        // which also requires the correct parent container
        !St(y, v) || // - In the case of a component, it could contain anything.
        y.shapeFlag & 70) ? p(y.el) : (
          // In other cases, the parent container is not actually used so we
          // just pass the block element here to avoid a DOM parentNode call.
          h
        )
      );
      I(
        y,
        v,
        T,
        null,
        _,
        m,
        b,
        x,
        !0
      );
    }
  }, bt = (a, u, h, _, m) => {
    if (u !== h) {
      if (u !== q)
        for (const b in u)
          !It(b) && !(b in h) && i(
            a,
            b,
            u[b],
            null,
            m,
            _
          );
      for (const b in h) {
        if (It(b)) continue;
        const x = h[b], S = u[b];
        x !== S && b !== "value" && i(a, b, S, x, m, _);
      }
      "value" in h && i(a, "value", u.value, h.value, m);
    }
  }, jt = (a, u, h, _, m, b, x, S, y) => {
    const v = u.el = a ? a.el : l(""), T = u.anchor = a ? a.anchor : l("");
    let { patchFlag: A, dynamicChildren: E, slotScopeIds: P } = u;
    P && (S = S ? S.concat(P) : P), a == null ? (n(v, h, _), n(T, h, _), He(
      // #10007
      // such fragment like `<></>` will be compiled into
      // a fragment which doesn't have a children.
      // In this case fallback to an empty array
      u.children || [],
      h,
      T,
      m,
      b,
      x,
      S,
      y
    )) : A > 0 && A & 64 && E && // #2715 the previous fragment could've been a BAILed one as a result
    // of renderSlot() with no valid children
    a.dynamicChildren ? (Xe(
      a.dynamicChildren,
      E,
      h,
      m,
      b,
      x,
      S
    ), // #2080 if the stable fragment has a key, it's a <template v-for> that may
    //  get moved around. Make sure all root level vnodes inherit el.
    // #2134 or if it's a component root, it may also get moved around
    // as the component is being moved.
    (u.key != null || m && u === m.subTree) && Vr(
      a,
      u,
      !0
      /* shallow */
    )) : V(
      a,
      u,
      h,
      T,
      m,
      b,
      x,
      S,
      y
    );
  }, Bt = (a, u, h, _, m, b, x, S, y) => {
    u.slotScopeIds = S, a == null ? u.shapeFlag & 512 ? m.ctx.activate(
      u,
      h,
      _,
      x,
      y
    ) : ms(
      u,
      h,
      _,
      m,
      b,
      x,
      y
    ) : dn(a, u, y);
  }, ms = (a, u, h, _, m, b, x) => {
    const S = a.component = Xo(
      a,
      _,
      m
    );
    if ($r(a) && (S.ctx.renderer = vt), Zo(S, !1, x), S.asyncDep) {
      if (m && m.registerDep(S, oe, x), !a.el) {
        const y = S.subTree = ye(ot);
        L(null, y, u, h);
      }
    } else
      oe(
        S,
        a,
        u,
        h,
        m,
        b,
        x
      );
  }, dn = (a, u, h) => {
    const _ = u.component = a.component;
    if (Wo(a, u, h))
      if (_.asyncDep && !_.asyncResolved) {
        z(_, u, h);
        return;
      } else
        _.next = u, _.update();
    else
      u.el = a.el, _.vnode = u;
  }, oe = (a, u, h, _, m, b, x) => {
    const S = () => {
      if (a.isMounted) {
        let { next: A, bu: E, u: P, parent: H, vnode: K } = a;
        {
          const Ie = Kr(a);
          if (Ie) {
            A && (A.el = K.el, z(a, A, x)), Ie.asyncDep.then(() => {
              a.isUnmounted || S();
            });
            return;
          }
        }
        let W = A, fe;
        tt(a, !1), A ? (A.el = K.el, z(a, A, x)) : A = K, E && vs(E), (fe = A.props && A.props.onVnodeBeforeUpdate) && $e(fe, H, A, K), tt(a, !0);
        const ue = $n(a), Ae = a.subTree;
        a.subTree = ue, I(
          Ae,
          ue,
          // parent may have changed if it's in a teleport
          p(Ae.el),
          // anchor may have changed if it's in a fragment
          Ut(Ae),
          a,
          m,
          b
        ), A.el = ue.el, W === null && Uo(a, ue.el), P && he(P, m), (fe = A.props && A.props.onVnodeUpdated) && he(
          () => $e(fe, H, A, K),
          m
        );
      } else {
        let A;
        const { el: E, props: P } = u, { bm: H, m: K, parent: W, root: fe, type: ue } = a, Ae = Et(u);
        tt(a, !1), H && vs(H), !Ae && (A = P && P.onVnodeBeforeMount) && $e(A, W, u), tt(a, !0);
        {
          fe.ce && fe.ce._injectChildStyle(ue);
          const Ie = a.subTree = $n(a);
          I(
            null,
            Ie,
            h,
            _,
            a,
            m,
            b
          ), u.el = Ie.el;
        }
        if (K && he(K, m), !Ae && (A = P && P.onVnodeMounted)) {
          const Ie = u;
          he(
            () => $e(A, W, Ie),
            m
          );
        }
        (u.shapeFlag & 256 || W && Et(W.vnode) && W.vnode.shapeFlag & 256) && a.a && he(a.a, m), a.isMounted = !0, u = h = _ = null;
      }
    };
    a.scope.on();
    const y = a.effect = new nr(S);
    a.scope.off();
    const v = a.update = y.run.bind(y), T = a.job = y.runIfDirty.bind(y);
    T.i = a, T.id = a.uid, y.scheduler = () => rn(T), tt(a, !0), v();
  }, z = (a, u, h) => {
    u.component = a;
    const _ = a.vnode.props;
    a.vnode = u, a.next = null, Co(a, u.props, _, h), Mo(a, u.children, h), ze(), wn(a), Ye();
  }, V = (a, u, h, _, m, b, x, S, y = !1) => {
    const v = a && a.children, T = a ? a.shapeFlag : 0, A = u.children, { patchFlag: E, shapeFlag: P } = u;
    if (E > 0) {
      if (E & 128) {
        Wt(
          v,
          A,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        return;
      } else if (E & 256) {
        Ze(
          v,
          A,
          h,
          _,
          m,
          b,
          x,
          S,
          y
        );
        return;
      }
    }
    P & 8 ? (T & 16 && _t(v, m, b), A !== v && d(h, A)) : T & 16 ? P & 16 ? Wt(
      v,
      A,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ) : _t(v, m, b, !0) : (T & 8 && d(h, ""), P & 16 && He(
      A,
      h,
      _,
      m,
      b,
      x,
      S,
      y
    ));
  }, Ze = (a, u, h, _, m, b, x, S, y) => {
    a = a || ft, u = u || ft;
    const v = a.length, T = u.length, A = Math.min(v, T);
    let E;
    for (E = 0; E < A; E++) {
      const P = u[E] = y ? Be(u[E]) : Te(u[E]);
      I(
        a[E],
        P,
        h,
        null,
        m,
        b,
        x,
        S,
        y
      );
    }
    v > T ? _t(
      a,
      m,
      b,
      !0,
      !1,
      A
    ) : He(
      u,
      h,
      _,
      m,
      b,
      x,
      S,
      y,
      A
    );
  }, Wt = (a, u, h, _, m, b, x, S, y) => {
    let v = 0;
    const T = u.length;
    let A = a.length - 1, E = T - 1;
    for (; v <= A && v <= E; ) {
      const P = a[v], H = u[v] = y ? Be(u[v]) : Te(u[v]);
      if (St(P, H))
        I(
          P,
          H,
          h,
          null,
          m,
          b,
          x,
          S,
          y
        );
      else
        break;
      v++;
    }
    for (; v <= A && v <= E; ) {
      const P = a[A], H = u[E] = y ? Be(u[E]) : Te(u[E]);
      if (St(P, H))
        I(
          P,
          H,
          h,
          null,
          m,
          b,
          x,
          S,
          y
        );
      else
        break;
      A--, E--;
    }
    if (v > A) {
      if (v <= E) {
        const P = E + 1, H = P < T ? u[P].el : _;
        for (; v <= E; )
          I(
            null,
            u[v] = y ? Be(u[v]) : Te(u[v]),
            h,
            H,
            m,
            b,
            x,
            S,
            y
          ), v++;
      }
    } else if (v > E)
      for (; v <= A; )
        xe(a[v], m, b, !0), v++;
    else {
      const P = v, H = v, K = /* @__PURE__ */ new Map();
      for (v = H; v <= E; v++) {
        const de = u[v] = y ? Be(u[v]) : Te(u[v]);
        de.key != null && K.set(de.key, v);
      }
      let W, fe = 0;
      const ue = E - H + 1;
      let Ae = !1, Ie = 0;
      const wt = new Array(ue);
      for (v = 0; v < ue; v++) wt[v] = 0;
      for (v = P; v <= A; v++) {
        const de = a[v];
        if (fe >= ue) {
          xe(de, m, b, !0);
          continue;
        }
        let Ce;
        if (de.key != null)
          Ce = K.get(de.key);
        else
          for (W = H; W <= E; W++)
            if (wt[W - H] === 0 && St(de, u[W])) {
              Ce = W;
              break;
            }
        Ce === void 0 ? xe(de, m, b, !0) : (wt[Ce - H] = v + 1, Ce >= Ie ? Ie = Ce : Ae = !0, I(
          de,
          u[Ce],
          h,
          null,
          m,
          b,
          x,
          S,
          y
        ), fe++);
      }
      const gn = Ae ? Po(wt) : ft;
      for (W = gn.length - 1, v = ue - 1; v >= 0; v--) {
        const de = H + v, Ce = u[de], mn = de + 1 < T ? u[de + 1].el : _;
        wt[v] === 0 ? I(
          null,
          Ce,
          h,
          mn,
          m,
          b,
          x,
          S,
          y
        ) : Ae && (W < 0 || v !== gn[W] ? Qe(Ce, h, mn, 2) : W--);
      }
    }
  }, Qe = (a, u, h, _, m = null) => {
    const { el: b, type: x, transition: S, children: y, shapeFlag: v } = a;
    if (v & 6) {
      Qe(a.component.subTree, u, h, _);
      return;
    }
    if (v & 128) {
      a.suspense.move(u, h, _);
      return;
    }
    if (v & 64) {
      x.move(a, u, h, vt);
      return;
    }
    if (x === J) {
      n(b, u, h);
      for (let A = 0; A < y.length; A++)
        Qe(y[A], u, h, _);
      n(a.anchor, u, h);
      return;
    }
    if (x === Cs) {
      Z(a, u, h);
      return;
    }
    if (_ !== 2 && v & 1 && S)
      if (_ === 0)
        S.beforeEnter(b), n(b, u, h), he(() => S.enter(b), m);
      else {
        const { leave: A, delayLeave: E, afterLeave: P } = S, H = () => n(b, u, h), K = () => {
          A(b, () => {
            H(), P && P();
          });
        };
        E ? E(b, H, K) : K();
      }
    else
      n(b, u, h);
  }, xe = (a, u, h, _ = !1, m = !1) => {
    const {
      type: b,
      props: x,
      ref: S,
      children: y,
      dynamicChildren: v,
      shapeFlag: T,
      patchFlag: A,
      dirs: E,
      cacheIndex: P
    } = a;
    if (A === -2 && (m = !1), S != null && ts(S, null, h, a, !0), P != null && (u.renderCache[P] = void 0), T & 256) {
      u.ctx.deactivate(a);
      return;
    }
    const H = T & 1 && E, K = !Et(a);
    let W;
    if (K && (W = x && x.onVnodeBeforeUnmount) && $e(W, u, a), T & 6)
      ci(a.component, h, _);
    else {
      if (T & 128) {
        a.suspense.unmount(h, _);
        return;
      }
      H && et(a, null, u, "beforeUnmount"), T & 64 ? a.type.remove(
        a,
        u,
        h,
        vt,
        _
      ) : v && // #5154
      // when v-once is used inside a block, setBlockTracking(-1) marks the
      // parent block with hasOnce: true
      // so that it doesn't take the fast path during unmount - otherwise
      // components nested in v-once are never unmounted.
      !v.hasOnce && // #1153: fast path should not be taken for non-stable (v-for) fragments
      (b !== J || A > 0 && A & 64) ? _t(
        v,
        u,
        h,
        !1,
        !0
      ) : (b === J && A & 384 || !m && T & 16) && _t(y, u, h), _ && hn(a);
    }
    (K && (W = x && x.onVnodeUnmounted) || H) && he(() => {
      W && $e(W, u, a), H && et(a, null, u, "unmounted");
    }, h);
  }, hn = (a) => {
    const { type: u, el: h, anchor: _, transition: m } = a;
    if (u === J) {
      ai(h, _);
      return;
    }
    if (u === Cs) {
      D(a);
      return;
    }
    const b = () => {
      r(h), m && !m.persisted && m.afterLeave && m.afterLeave();
    };
    if (a.shapeFlag & 1 && m && !m.persisted) {
      const { leave: x, delayLeave: S } = m, y = () => x(h, b);
      S ? S(a.el, b, y) : y();
    } else
      b();
  }, ai = (a, u) => {
    let h;
    for (; a !== u; )
      h = g(a), r(a), a = h;
    r(u);
  }, ci = (a, u, h) => {
    const { bum: _, scope: m, job: b, subTree: x, um: S, m: y, a: v } = a;
    Cn(y), Cn(v), _ && vs(_), m.stop(), b && (b.flags |= 8, xe(x, a, u, h)), S && he(S, u), he(() => {
      a.isUnmounted = !0;
    }, u), u && u.pendingBranch && !u.isUnmounted && a.asyncDep && !a.asyncResolved && a.suspenseId === u.pendingId && (u.deps--, u.deps === 0 && u.resolve());
  }, _t = (a, u, h, _ = !1, m = !1, b = 0) => {
    for (let x = b; x < a.length; x++)
      xe(a[x], u, h, _, m);
  }, Ut = (a) => {
    if (a.shapeFlag & 6)
      return Ut(a.component.subTree);
    if (a.shapeFlag & 128)
      return a.suspense.next();
    const u = g(a.anchor || a.el), h = u && u[no];
    return h ? g(h) : u;
  };
  let bs = !1;
  const pn = (a, u, h) => {
    a == null ? u._vnode && xe(u._vnode, null, null, !0) : I(
      u._vnode || null,
      a,
      u,
      null,
      null,
      null,
      h
    ), u._vnode = a, bs || (bs = !0, wn(), xr(), bs = !1);
  }, vt = {
    p: I,
    um: xe,
    m: Qe,
    r: hn,
    mt: ms,
    mc: He,
    pc: V,
    pbc: Xe,
    n: Ut,
    o: e
  };
  return {
    render: pn,
    hydrate: void 0,
    createApp: xo(pn)
  };
}
function Is({ type: e, props: t }, s) {
  return s === "svg" && e === "foreignObject" || s === "mathml" && e === "annotation-xml" && t && t.encoding && t.encoding.includes("html") ? void 0 : s;
}
function tt({ effect: e, job: t }, s) {
  s ? (e.flags |= 32, t.flags |= 4) : (e.flags &= -33, t.flags &= -5);
}
function Do(e, t) {
  return (!e || e && !e.pendingBranch) && t && !t.persisted;
}
function Vr(e, t, s = !1) {
  const n = e.children, r = t.children;
  if (k(n) && k(r))
    for (let i = 0; i < n.length; i++) {
      const o = n[i];
      let l = r[i];
      l.shapeFlag & 1 && !l.dynamicChildren && ((l.patchFlag <= 0 || l.patchFlag === 32) && (l = r[i] = Be(r[i]), l.el = o.el), !s && l.patchFlag !== -2 && Vr(o, l)), l.type === ps && (l.el = o.el);
    }
}
function Po(e) {
  const t = e.slice(), s = [0];
  let n, r, i, o, l;
  const c = e.length;
  for (n = 0; n < c; n++) {
    const f = e[n];
    if (f !== 0) {
      if (r = s[s.length - 1], e[r] < f) {
        t[n] = r, s.push(n);
        continue;
      }
      for (i = 0, o = s.length - 1; i < o; )
        l = i + o >> 1, e[s[l]] < f ? i = l + 1 : o = l;
      f < e[s[i]] && (i > 0 && (t[n] = s[i - 1]), s[i] = n);
    }
  }
  for (i = s.length, o = s[i - 1]; i-- > 0; )
    s[i] = o, o = t[o];
  return s;
}
function Kr(e) {
  const t = e.subTree.component;
  if (t)
    return t.asyncDep && !t.asyncResolved ? t : Kr(t);
}
function Cn(e) {
  if (e)
    for (let t = 0; t < e.length; t++)
      e[t].flags |= 8;
}
const ko = Symbol.for("v-scx"), Fo = () => Jt(ko);
function zt(e, t, s) {
  return Gr(e, t, s);
}
function Gr(e, t, s = q) {
  const { immediate: n, deep: r, flush: i, once: o } = s, l = ie({}, s), c = t && n || !t && i !== "post";
  let f;
  if (kt) {
    if (i === "sync") {
      const w = Fo();
      f = w.__watcherHandles || (w.__watcherHandles = []);
    } else if (!c) {
      const w = () => {
      };
      return w.stop = Oe, w.resume = Oe, w.pause = Oe, w;
    }
  }
  const d = ce;
  l.call = (w, R, I) => Re(w, d, R, I);
  let p = !1;
  i === "post" ? l.scheduler = (w) => {
    he(w, d && d.suspense);
  } : i !== "sync" && (p = !0, l.scheduler = (w, R) => {
    R ? w() : rn(w);
  }), l.augmentJob = (w) => {
    t && (w.flags |= 4), p && (w.flags |= 2, d && (w.id = d.uid, w.i = d));
  };
  const g = Zi(e, t, l);
  return kt && (f ? f.push(g) : c && g()), g;
}
function No(e, t, s) {
  const n = this.proxy, r = Q(e) ? e.includes(".") ? qr(n, e) : () => n[e] : e.bind(n, n);
  let i;
  F(t) ? i = t : (i = t.handler, s = t);
  const o = Lt(this), l = Gr(r, i.bind(n), s);
  return o(), l;
}
function qr(e, t) {
  const s = t.split(".");
  return () => {
    let n = e;
    for (let r = 0; r < s.length && n; r++)
      n = n[s[r]];
    return n;
  };
}
const Lo = (e, t) => t === "modelValue" || t === "model-value" ? e.modelModifiers : e[`${t}Modifiers`] || e[`${Ge(t)}Modifiers`] || e[`${lt(t)}Modifiers`];
function Ho(e, t, ...s) {
  if (e.isUnmounted) return;
  const n = e.vnode.props || q;
  let r = s;
  const i = t.startsWith("update:"), o = i && Lo(n, t.slice(7));
  o && (o.trim && (r = s.map((d) => Q(d) ? d.trim() : d)), o.number && (r = s.map(bi)));
  let l, c = n[l = _s(t)] || // also try camelCase event handler (#2249)
  n[l = _s(Ge(t))];
  !c && i && (c = n[l = _s(lt(t))]), c && Re(
    c,
    e,
    6,
    r
  );
  const f = n[l + "Once"];
  if (f) {
    if (!e.emitted)
      e.emitted = {};
    else if (e.emitted[l])
      return;
    e.emitted[l] = !0, Re(
      f,
      e,
      6,
      r
    );
  }
}
function Jr(e, t, s = !1) {
  const n = t.emitsCache, r = n.get(e);
  if (r !== void 0)
    return r;
  const i = e.emits;
  let o = {}, l = !1;
  if (!F(e)) {
    const c = (f) => {
      const d = Jr(f, t, !0);
      d && (l = !0, ie(o, d));
    };
    !s && t.mixins.length && t.mixins.forEach(c), e.extends && c(e.extends), e.mixins && e.mixins.forEach(c);
  }
  return !i && !l ? (Y(e) && n.set(e, null), null) : (k(i) ? i.forEach((c) => o[c] = null) : ie(o, i), Y(e) && n.set(e, o), o);
}
function hs(e, t) {
  return !e || !os(t) ? !1 : (t = t.slice(2).replace(/Once$/, ""), B(e, t[0].toLowerCase() + t.slice(1)) || B(e, lt(t)) || B(e, t));
}
function $n(e) {
  const {
    type: t,
    vnode: s,
    proxy: n,
    withProxy: r,
    propsOptions: [i],
    slots: o,
    attrs: l,
    emit: c,
    render: f,
    renderCache: d,
    props: p,
    data: g,
    setupState: w,
    ctx: R,
    inheritAttrs: I
  } = e, U = es(e);
  let L, X;
  try {
    if (s.shapeFlag & 4) {
      const D = r || n, ee = D;
      L = Te(
        f.call(
          ee,
          D,
          d,
          p,
          w,
          g,
          R
        )
      ), X = l;
    } else {
      const D = t;
      L = Te(
        D.length > 1 ? D(
          p,
          { attrs: l, slots: o, emit: c }
        ) : D(
          p,
          null
        )
      ), X = t.props ? l : jo(l);
    }
  } catch (D) {
    Mt.length = 0, fs(D, e, 1), L = ye(ot);
  }
  let Z = L;
  if (X && I !== !1) {
    const D = Object.keys(X), { shapeFlag: ee } = Z;
    D.length && ee & 7 && (i && D.some(qs) && (X = Bo(
      X,
      i
    )), Z = mt(Z, X, !1, !0));
  }
  return s.dirs && (Z = mt(Z, null, !1, !0), Z.dirs = Z.dirs ? Z.dirs.concat(s.dirs) : s.dirs), s.transition && on(Z, s.transition), L = Z, es(U), L;
}
const jo = (e) => {
  let t;
  for (const s in e)
    (s === "class" || s === "style" || os(s)) && ((t || (t = {}))[s] = e[s]);
  return t;
}, Bo = (e, t) => {
  const s = {};
  for (const n in e)
    (!qs(n) || !(n.slice(9) in t)) && (s[n] = e[n]);
  return s;
};
function Wo(e, t, s) {
  const { props: n, children: r, component: i } = e, { props: o, children: l, patchFlag: c } = t, f = i.emitsOptions;
  if (t.dirs || t.transition)
    return !0;
  if (s && c >= 0) {
    if (c & 1024)
      return !0;
    if (c & 16)
      return n ? En(n, o, f) : !!o;
    if (c & 8) {
      const d = t.dynamicProps;
      for (let p = 0; p < d.length; p++) {
        const g = d[p];
        if (o[g] !== n[g] && !hs(f, g))
          return !0;
      }
    }
  } else
    return (r || l) && (!l || !l.$stable) ? !0 : n === o ? !1 : n ? o ? En(n, o, f) : !0 : !!o;
  return !1;
}
function En(e, t, s) {
  const n = Object.keys(t);
  if (n.length !== Object.keys(e).length)
    return !0;
  for (let r = 0; r < n.length; r++) {
    const i = n[r];
    if (t[i] !== e[i] && !hs(s, i))
      return !0;
  }
  return !1;
}
function Uo({ vnode: e, parent: t }, s) {
  for (; t; ) {
    const n = t.subTree;
    if (n.suspense && n.suspense.activeBranch === e && (n.el = e.el), n === e)
      (e = t.vnode).el = s, t = t.parent;
    else
      break;
  }
}
const zr = (e) => e.__isSuspense;
function Vo(e, t) {
  t && t.pendingBranch ? k(e) ? t.effects.push(...e) : t.effects.push(e) : to(e);
}
const J = Symbol.for("v-fgt"), ps = Symbol.for("v-txt"), ot = Symbol.for("v-cmt"), Cs = Symbol.for("v-stc"), Mt = [];
let me = null;
function $(e = !1) {
  Mt.push(me = e ? null : []);
}
function Ko() {
  Mt.pop(), me = Mt[Mt.length - 1] || null;
}
let Pt = 1;
function Tn(e, t = !1) {
  Pt += e, e < 0 && me && t && (me.hasOnce = !0);
}
function Yr(e) {
  return e.dynamicChildren = Pt > 0 ? me || ft : null, Ko(), Pt > 0 && me && me.push(e), e;
}
function O(e, t, s, n, r, i) {
  return Yr(
    C(
      e,
      t,
      s,
      n,
      r,
      i,
      !0
    )
  );
}
function Ve(e, t, s, n, r) {
  return Yr(
    ye(
      e,
      t,
      s,
      n,
      r,
      !0
    )
  );
}
function Xr(e) {
  return e ? e.__v_isVNode === !0 : !1;
}
function St(e, t) {
  return e.type === t.type && e.key === t.key;
}
const Zr = ({ key: e }) => e ?? null, Yt = ({
  ref: e,
  ref_key: t,
  ref_for: s
}) => (typeof e == "number" && (e = "" + e), e != null ? Q(e) || re(e) || F(e) ? { i: Me, r: e, k: t, f: !!s } : e : null);
function C(e, t = null, s = null, n = 0, r = null, i = e === J ? 0 : 1, o = !1, l = !1) {
  const c = {
    __v_isVNode: !0,
    __v_skip: !0,
    type: e,
    props: t,
    key: t && Zr(t),
    ref: t && Yt(t),
    scopeId: Ir,
    slotScopeIds: null,
    children: s,
    component: null,
    suspense: null,
    ssContent: null,
    ssFallback: null,
    dirs: null,
    transition: null,
    el: null,
    anchor: null,
    target: null,
    targetStart: null,
    targetAnchor: null,
    staticCount: 0,
    shapeFlag: i,
    patchFlag: n,
    dynamicProps: r,
    dynamicChildren: null,
    appContext: null,
    ctx: Me
  };
  return l ? (cn(c, s), i & 128 && e.normalize(c)) : s && (c.shapeFlag |= Q(s) ? 8 : 16), Pt > 0 && // avoid a block node from tracking itself
  !o && // has current parent block
  me && // presence of a patch flag indicates this node needs patching on updates.
  // component nodes also should always be patched, because even if the
  // component doesn't need to update, it needs to persist the instance on to
  // the next vnode so that it can be properly unmounted later.
  (c.patchFlag > 0 || i & 6) && // the EVENTS flag is only for hydration and if it is the only flag, the
  // vnode should not be considered dynamic due to handler caching.
  c.patchFlag !== 32 && me.push(c), c;
}
const ye = Go;
function Go(e, t = null, s = null, n = 0, r = null, i = !1) {
  if ((!e || e === go) && (e = ot), Xr(e)) {
    const l = mt(
      e,
      t,
      !0
      /* mergeRef: true */
    );
    return s && cn(l, s), Pt > 0 && !i && me && (l.shapeFlag & 6 ? me[me.indexOf(e)] = l : me.push(l)), l.patchFlag = -2, l;
  }
  if (sl(e) && (e = e.__vccOpts), t) {
    t = qo(t);
    let { class: l, style: c } = t;
    l && !Q(l) && (t.class = Je(l)), Y(c) && (nn(c) && !k(c) && (c = ie({}, c)), t.style = ge(c));
  }
  const o = Q(e) ? 1 : zr(e) ? 128 : ro(e) ? 64 : Y(e) ? 4 : F(e) ? 2 : 0;
  return C(
    e,
    t,
    s,
    n,
    r,
    o,
    i,
    !0
  );
}
function qo(e) {
  return e ? nn(e) || Nr(e) ? ie({}, e) : e : null;
}
function mt(e, t, s = !1, n = !1) {
  const { props: r, ref: i, patchFlag: o, children: l, transition: c } = e, f = t ? Jo(r || {}, t) : r, d = {
    __v_isVNode: !0,
    __v_skip: !0,
    type: e.type,
    props: f,
    key: f && Zr(f),
    ref: t && t.ref ? (
      // #2078 in the case of <component :is="vnode" ref="extra"/>
      // if the vnode itself already has a ref, cloneVNode will need to merge
      // the refs so the single vnode can be set on multiple refs
      s && i ? k(i) ? i.concat(Yt(t)) : [i, Yt(t)] : Yt(t)
    ) : i,
    scopeId: e.scopeId,
    slotScopeIds: e.slotScopeIds,
    children: l,
    target: e.target,
    targetStart: e.targetStart,
    targetAnchor: e.targetAnchor,
    staticCount: e.staticCount,
    shapeFlag: e.shapeFlag,
    // if the vnode is cloned with extra props, we can no longer assume its
    // existing patch flag to be reliable and need to add the FULL_PROPS flag.
    // note: preserve flag for fragments since they use the flag for children
    // fast paths only.
    patchFlag: t && e.type !== J ? o === -1 ? 16 : o | 16 : o,
    dynamicProps: e.dynamicProps,
    dynamicChildren: e.dynamicChildren,
    appContext: e.appContext,
    dirs: e.dirs,
    transition: c,
    // These should technically only be non-null on mounted VNodes. However,
    // they *should* be copied for kept-alive vnodes. So we just always copy
    // them since them being non-null during a mount doesn't affect the logic as
    // they will simply be overwritten.
    component: e.component,
    suspense: e.suspense,
    ssContent: e.ssContent && mt(e.ssContent),
    ssFallback: e.ssFallback && mt(e.ssFallback),
    el: e.el,
    anchor: e.anchor,
    ctx: e.ctx,
    ce: e.ce
  };
  return c && n && on(
    d,
    c.clone(d)
  ), d;
}
function ve(e = " ", t = 0) {
  return ye(ps, null, e, t);
}
function te(e = "", t = !1) {
  return t ? ($(), Ve(ot, null, e)) : ye(ot, null, e);
}
function Te(e) {
  return e == null || typeof e == "boolean" ? ye(ot) : k(e) ? ye(
    J,
    null,
    // #3666, avoid reference pollution when reusing vnode
    e.slice()
  ) : Xr(e) ? Be(e) : ye(ps, null, String(e));
}
function Be(e) {
  return e.el === null && e.patchFlag !== -1 || e.memo ? e : mt(e);
}
function cn(e, t) {
  let s = 0;
  const { shapeFlag: n } = e;
  if (t == null)
    t = null;
  else if (k(t))
    s = 16;
  else if (typeof t == "object")
    if (n & 65) {
      const r = t.default;
      r && (r._c && (r._d = !1), cn(e, r()), r._c && (r._d = !0));
      return;
    } else {
      s = 32;
      const r = t._;
      !r && !Nr(t) ? t._ctx = Me : r === 3 && Me && (Me.slots._ === 1 ? t._ = 1 : (t._ = 2, e.patchFlag |= 1024));
    }
  else F(t) ? (t = { default: t, _ctx: Me }, s = 32) : (t = String(t), n & 64 ? (s = 16, t = [ve(t)]) : s = 8);
  e.children = t, e.shapeFlag |= s;
}
function Jo(...e) {
  const t = {};
  for (let s = 0; s < e.length; s++) {
    const n = e[s];
    for (const r in n)
      if (r === "class")
        t.class !== n.class && (t.class = Je([t.class, n.class]));
      else if (r === "style")
        t.style = ge([t.style, n.style]);
      else if (os(r)) {
        const i = t[r], o = n[r];
        o && i !== o && !(k(i) && i.includes(o)) && (t[r] = i ? [].concat(i, o) : o);
      } else r !== "" && (t[r] = n[r]);
  }
  return t;
}
function $e(e, t, s, n = null) {
  Re(e, t, 7, [
    s,
    n
  ]);
}
const zo = Pr();
let Yo = 0;
function Xo(e, t, s) {
  const n = e.type, r = (t ? t.appContext : e.appContext) || zo, i = {
    uid: Yo++,
    vnode: e,
    type: n,
    parent: t,
    appContext: r,
    root: null,
    // to be immediately set
    next: null,
    subTree: null,
    // will be set synchronously right after creation
    effect: null,
    update: null,
    // will be set synchronously right after creation
    job: null,
    scope: new Ai(
      !0
      /* detached */
    ),
    render: null,
    proxy: null,
    exposed: null,
    exposeProxy: null,
    withProxy: null,
    provides: t ? t.provides : Object.create(r.provides),
    ids: t ? t.ids : ["", 0, 0],
    accessCache: null,
    renderCache: [],
    // local resolved assets
    components: null,
    directives: null,
    // resolved props and emits options
    propsOptions: Hr(n, r),
    emitsOptions: Jr(n, r),
    // emit
    emit: null,
    // to be set immediately
    emitted: null,
    // props default value
    propsDefaults: q,
    // inheritAttrs
    inheritAttrs: n.inheritAttrs,
    // state
    ctx: q,
    data: q,
    props: q,
    attrs: q,
    slots: q,
    refs: q,
    setupState: q,
    setupContext: null,
    // suspense related
    suspense: s,
    suspenseId: s ? s.pendingId : 0,
    asyncDep: null,
    asyncResolved: !1,
    // lifecycle hooks
    // not using enums here because it results in computed properties
    isMounted: !1,
    isUnmounted: !1,
    isDeactivated: !1,
    bc: null,
    c: null,
    bm: null,
    m: null,
    bu: null,
    u: null,
    um: null,
    bum: null,
    da: null,
    a: null,
    rtg: null,
    rtc: null,
    ec: null,
    sp: null
  };
  return i.ctx = { _: i }, i.root = t ? t.root : i, i.emit = Ho.bind(null, i), e.ce && e.ce(i), i;
}
let ce = null, ns, Bs;
{
  const e = cs(), t = (s, n) => {
    let r;
    return (r = e[s]) || (r = e[s] = []), r.push(n), (i) => {
      r.length > 1 ? r.forEach((o) => o(i)) : r[0](i);
    };
  };
  ns = t(
    "__VUE_INSTANCE_SETTERS__",
    (s) => ce = s
  ), Bs = t(
    "__VUE_SSR_SETTERS__",
    (s) => kt = s
  );
}
const Lt = (e) => {
  const t = ce;
  return ns(e), e.scope.on(), () => {
    e.scope.off(), ns(t);
  };
}, Mn = () => {
  ce && ce.scope.off(), ns(null);
};
function Qr(e) {
  return e.vnode.shapeFlag & 4;
}
let kt = !1;
function Zo(e, t = !1, s = !1) {
  t && Bs(t);
  const { props: n, children: r } = e.vnode, i = Qr(e);
  Io(e, n, i, t), To(e, r, s);
  const o = i ? Qo(e, t) : void 0;
  return t && Bs(!1), o;
}
function Qo(e, t) {
  const s = e.type;
  e.accessCache = /* @__PURE__ */ Object.create(null), e.proxy = new Proxy(e.ctx, mo);
  const { setup: n } = s;
  if (n) {
    ze();
    const r = e.setupContext = n.length > 1 ? tl(e) : null, i = Lt(e), o = Nt(
      n,
      e,
      0,
      [
        e.props,
        r
      ]
    ), l = zn(o);
    if (Ye(), i(), (l || e.sp) && !Et(e) && Cr(e), l) {
      if (o.then(Mn, Mn), t)
        return o.then((c) => {
          On(e, c);
        }).catch((c) => {
          fs(c, e, 0);
        });
      e.asyncDep = o;
    } else
      On(e, o);
  } else
    ei(e);
}
function On(e, t, s) {
  F(t) ? e.type.__ssrInlineRender ? e.ssrRender = t : e.render = t : Y(t) && (e.setupState = vr(t)), ei(e);
}
function ei(e, t, s) {
  const n = e.type;
  e.render || (e.render = n.render || Oe);
  {
    const r = Lt(e);
    ze();
    try {
      bo(e);
    } finally {
      Ye(), r();
    }
  }
}
const el = {
  get(e, t) {
    return se(e, "get", ""), e[t];
  }
};
function tl(e) {
  const t = (s) => {
    e.exposed = s || {};
  };
  return {
    attrs: new Proxy(e.attrs, el),
    slots: e.slots,
    emit: e.emit,
    expose: t
  };
}
function un(e) {
  return e.exposed ? e.exposeProxy || (e.exposeProxy = new Proxy(vr(Ki(e.exposed)), {
    get(t, s) {
      if (s in t)
        return t[s];
      if (s in Tt)
        return Tt[s](e);
    },
    has(t, s) {
      return s in t || s in Tt;
    }
  })) : e.proxy;
}
function sl(e) {
  return F(e) && "__vccOpts" in e;
}
const rt = (e, t) => Yi(e, t, kt), nl = "3.5.13";
/**
* @vue/runtime-dom v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let Ws;
const Rn = typeof window < "u" && window.trustedTypes;
if (Rn)
  try {
    Ws = /* @__PURE__ */ Rn.createPolicy("vue", {
      createHTML: (e) => e
    });
  } catch {
  }
const ti = Ws ? (e) => Ws.createHTML(e) : (e) => e, rl = "http://www.w3.org/2000/svg", il = "http://www.w3.org/1998/Math/MathML", Pe = typeof document < "u" ? document : null, Dn = Pe && /* @__PURE__ */ Pe.createElement("template"), ol = {
  insert: (e, t, s) => {
    t.insertBefore(e, s || null);
  },
  remove: (e) => {
    const t = e.parentNode;
    t && t.removeChild(e);
  },
  createElement: (e, t, s, n) => {
    const r = t === "svg" ? Pe.createElementNS(rl, e) : t === "mathml" ? Pe.createElementNS(il, e) : s ? Pe.createElement(e, { is: s }) : Pe.createElement(e);
    return e === "select" && n && n.multiple != null && r.setAttribute("multiple", n.multiple), r;
  },
  createText: (e) => Pe.createTextNode(e),
  createComment: (e) => Pe.createComment(e),
  setText: (e, t) => {
    e.nodeValue = t;
  },
  setElementText: (e, t) => {
    e.textContent = t;
  },
  parentNode: (e) => e.parentNode,
  nextSibling: (e) => e.nextSibling,
  querySelector: (e) => Pe.querySelector(e),
  setScopeId(e, t) {
    e.setAttribute(t, "");
  },
  // __UNSAFE__
  // Reason: innerHTML.
  // Static content here can only come from compiled templates.
  // As long as the user only uses trusted templates, this is safe.
  insertStaticContent(e, t, s, n, r, i) {
    const o = s ? s.previousSibling : t.lastChild;
    if (r && (r === i || r.nextSibling))
      for (; t.insertBefore(r.cloneNode(!0), s), !(r === i || !(r = r.nextSibling)); )
        ;
    else {
      Dn.innerHTML = ti(
        n === "svg" ? `<svg>${e}</svg>` : n === "mathml" ? `<math>${e}</math>` : e
      );
      const l = Dn.content;
      if (n === "svg" || n === "mathml") {
        const c = l.firstChild;
        for (; c.firstChild; )
          l.appendChild(c.firstChild);
        l.removeChild(c);
      }
      t.insertBefore(l, s);
    }
    return [
      // first
      o ? o.nextSibling : t.firstChild,
      // last
      s ? s.previousSibling : t.lastChild
    ];
  }
}, ll = Symbol("_vtc");
function al(e, t, s) {
  const n = e[ll];
  n && (t = (t ? [t, ...n] : [...n]).join(" ")), t == null ? e.removeAttribute("class") : s ? e.setAttribute("class", t) : e.className = t;
}
const Pn = Symbol("_vod"), cl = Symbol("_vsh"), ul = Symbol(""), fl = /(^|;)\s*display\s*:/;
function dl(e, t, s) {
  const n = e.style, r = Q(s);
  let i = !1;
  if (s && !r) {
    if (t)
      if (Q(t))
        for (const o of t.split(";")) {
          const l = o.slice(0, o.indexOf(":")).trim();
          s[l] == null && Xt(n, l, "");
        }
      else
        for (const o in t)
          s[o] == null && Xt(n, o, "");
    for (const o in s)
      o === "display" && (i = !0), Xt(n, o, s[o]);
  } else if (r) {
    if (t !== s) {
      const o = n[ul];
      o && (s += ";" + o), n.cssText = s, i = fl.test(s);
    }
  } else t && e.removeAttribute("style");
  Pn in e && (e[Pn] = i ? n.display : "", e[cl] && (n.display = "none"));
}
const kn = /\s*!important$/;
function Xt(e, t, s) {
  if (k(s))
    s.forEach((n) => Xt(e, t, n));
  else if (s == null && (s = ""), t.startsWith("--"))
    e.setProperty(t, s);
  else {
    const n = hl(e, t);
    kn.test(s) ? e.setProperty(
      lt(n),
      s.replace(kn, ""),
      "important"
    ) : e[n] = s;
  }
}
const Fn = ["Webkit", "Moz", "ms"], $s = {};
function hl(e, t) {
  const s = $s[t];
  if (s)
    return s;
  let n = Ge(t);
  if (n !== "filter" && n in e)
    return $s[t] = n;
  n = Zn(n);
  for (let r = 0; r < Fn.length; r++) {
    const i = Fn[r] + n;
    if (i in e)
      return $s[t] = i;
  }
  return t;
}
const Nn = "http://www.w3.org/1999/xlink";
function Ln(e, t, s, n, r, i = xi(t)) {
  n && t.startsWith("xlink:") ? s == null ? e.removeAttributeNS(Nn, t.slice(6, t.length)) : e.setAttributeNS(Nn, t, s) : s == null || i && !er(s) ? e.removeAttribute(t) : e.setAttribute(
    t,
    i ? "" : qe(s) ? String(s) : s
  );
}
function Hn(e, t, s, n, r) {
  if (t === "innerHTML" || t === "textContent") {
    s != null && (e[t] = t === "innerHTML" ? ti(s) : s);
    return;
  }
  const i = e.tagName;
  if (t === "value" && i !== "PROGRESS" && // custom elements may use _value internally
  !i.includes("-")) {
    const l = i === "OPTION" ? e.getAttribute("value") || "" : e.value, c = s == null ? (
      // #11647: value should be set as empty string for null and undefined,
      // but <input type="checkbox"> should be set as 'on'.
      e.type === "checkbox" ? "on" : ""
    ) : String(s);
    (l !== c || !("_value" in e)) && (e.value = c), s == null && e.removeAttribute(t), e._value = s;
    return;
  }
  let o = !1;
  if (s === "" || s == null) {
    const l = typeof e[t];
    l === "boolean" ? s = er(s) : s == null && l === "string" ? (s = "", o = !0) : l === "number" && (s = 0, o = !0);
  }
  try {
    e[t] = s;
  } catch {
  }
  o && e.removeAttribute(r || t);
}
function pl(e, t, s, n) {
  e.addEventListener(t, s, n);
}
function gl(e, t, s, n) {
  e.removeEventListener(t, s, n);
}
const jn = Symbol("_vei");
function ml(e, t, s, n, r = null) {
  const i = e[jn] || (e[jn] = {}), o = i[t];
  if (n && o)
    o.value = n;
  else {
    const [l, c] = bl(t);
    if (n) {
      const f = i[t] = wl(
        n,
        r
      );
      pl(e, l, f, c);
    } else o && (gl(e, l, o, c), i[t] = void 0);
  }
}
const Bn = /(?:Once|Passive|Capture)$/;
function bl(e) {
  let t;
  if (Bn.test(e)) {
    t = {};
    let n;
    for (; n = e.match(Bn); )
      e = e.slice(0, e.length - n[0].length), t[n[0].toLowerCase()] = !0;
  }
  return [e[2] === ":" ? e.slice(3) : lt(e.slice(2)), t];
}
let Es = 0;
const _l = /* @__PURE__ */ Promise.resolve(), vl = () => Es || (_l.then(() => Es = 0), Es = Date.now());
function wl(e, t) {
  const s = (n) => {
    if (!n._vts)
      n._vts = Date.now();
    else if (n._vts <= s.attached)
      return;
    Re(
      yl(n, s.value),
      t,
      5,
      [n]
    );
  };
  return s.value = e, s.attached = vl(), s;
}
function yl(e, t) {
  if (k(t)) {
    const s = e.stopImmediatePropagation;
    return e.stopImmediatePropagation = () => {
      s.call(e), e._stopped = !0;
    }, t.map(
      (n) => (r) => !r._stopped && n && n(r)
    );
  } else
    return t;
}
const Wn = (e) => e.charCodeAt(0) === 111 && e.charCodeAt(1) === 110 && // lowercase letter
e.charCodeAt(2) > 96 && e.charCodeAt(2) < 123, Sl = (e, t, s, n, r, i) => {
  const o = r === "svg";
  t === "class" ? al(e, n, o) : t === "style" ? dl(e, s, n) : os(t) ? qs(t) || ml(e, t, s, n, i) : (t[0] === "." ? (t = t.slice(1), !0) : t[0] === "^" ? (t = t.slice(1), !1) : xl(e, t, n, o)) ? (Hn(e, t, n), !e.tagName.includes("-") && (t === "value" || t === "checked" || t === "selected") && Ln(e, t, n, o, i, t !== "value")) : /* #11081 force set props for possible async custom element */ e._isVueCE && (/[A-Z]/.test(t) || !Q(n)) ? Hn(e, Ge(t), n, i, t) : (t === "true-value" ? e._trueValue = n : t === "false-value" && (e._falseValue = n), Ln(e, t, n, o));
};
function xl(e, t, s, n) {
  if (n)
    return !!(t === "innerHTML" || t === "textContent" || t in e && Wn(t) && F(s));
  if (t === "spellcheck" || t === "draggable" || t === "translate" || t === "form" || t === "list" && e.tagName === "INPUT" || t === "type" && e.tagName === "TEXTAREA")
    return !1;
  if (t === "width" || t === "height") {
    const r = e.tagName;
    if (r === "IMG" || r === "VIDEO" || r === "CANVAS" || r === "SOURCE")
      return !1;
  }
  return Wn(t) && Q(s) ? !1 : t in e;
}
const Al = /* @__PURE__ */ ie({ patchProp: Sl }, ol);
let Un;
function Il() {
  return Un || (Un = Oo(Al));
}
const Cl = (...e) => {
  const t = Il().createApp(...e), { mount: s } = t;
  return t.mount = (n) => {
    const r = El(n);
    if (!r) return;
    const i = t._component;
    !F(i) && !i.render && !i.template && (i.template = r.innerHTML), r.nodeType === 1 && (r.textContent = "");
    const o = s(r, !1, $l(r));
    return r instanceof Element && (r.removeAttribute("v-cloak"), r.setAttribute("data-v-app", "")), o;
  }, t;
};
function $l(e) {
  if (e instanceof SVGElement)
    return "svg";
  if (typeof MathMLElement == "function" && e instanceof MathMLElement)
    return "mathml";
}
function El(e) {
  return Q(e) ? document.querySelector(e) : e;
}
const Tl = /* @__PURE__ */ new Set();
function Ts(e) {
  return e.executionHost !== null && Tl.has(e.executionHost.trim().toLowerCase());
}
function Ml(e) {
  var t;
  return !!((t = e.executionHost) != null && t.trim());
}
function Ol(e, t, s) {
  return e.logs.filter((n) => {
    if (n.cursor <= s.get(n.runId)) return !1;
    if (t.mode === "all") return !0;
    if (n.runId !== t.runId) return !1;
    const r = e.runs[n.runId];
    return (n.phaseId && (r == null ? void 0 : r.instanceOfPhase[n.phaseId]) || n.instanceId || n.phaseId) === t.instanceId;
  });
}
function Rl(e, t, s) {
  s.set(t, Math.max(s.get(t), e.maxCursor));
}
const Us = "@runner", Vn = 5e3;
function Dl() {
  return { runs: {}, logs: [], seen: {}, maxCursor: 0 };
}
function si(e) {
  return e.outcome !== null || e.abandoned;
}
function Pl(e) {
  return Object.values(e.phases).sort((t, s) => t.order - s.order);
}
function qt(e) {
  e.visible = Pl(e).map((t) => t.instanceId);
}
function kl(e, t, s) {
  e.visible = e.visible.map((n) => n === t ? s : n);
  for (const n of e.arrows)
    n.from === t && (n.from = s), n.to === t && (n.to = s);
}
const Fl = /* @__PURE__ */ new Set([
  "phase_start",
  "bound",
  "progress",
  "tool_call",
  "tool_result",
  "message",
  "log"
]);
function Kn(e) {
  return {
    runId: e.run_id,
    adwName: e.adw_name,
    status: e.status,
    startedAt: e.started_at,
    endedAt: e.ended_at,
    failure: e.failure,
    phases: {},
    instanceOfPhase: {},
    arrows: [],
    visible: [],
    executionHost: e.execution_host ?? null
  };
}
function ni(e, t) {
  return {
    instanceId: t,
    runId: e.run_id,
    phaseId: "",
    name: e.phase_name || t,
    attempt: e.attempt,
    className: "",
    purpose: "",
    order: e.cursor,
    constructed: !1,
    started: !1,
    outcome: null,
    abandoned: !1,
    startedAt: 0,
    endedAt: 0,
    lastProgressAt: 0,
    waitDeadlineAt: null,
    waitReason: "",
    cleanup: "",
    error: "",
    errorAt: ""
  };
}
function Nl(e, t) {
  return t.phase_id && e.instanceOfPhase[t.phase_id] ? e.instanceOfPhase[t.phase_id] : t.instance_id || t.phase_id;
}
function Ll(e, t) {
  const s = t.instance_id, n = e.phases[t.phase_id], r = e.phases[s] ?? ni(t, s);
  return n && n !== r && (r.started = r.started || n.started, r.startedAt = r.startedAt || n.startedAt, r.lastProgressAt = Math.max(
    r.lastProgressAt,
    n.lastProgressAt
  ), r.outcome = r.outcome ?? n.outcome, r.endedAt = r.endedAt || n.endedAt, r.error = r.error || n.error, r.errorAt = r.errorAt || n.errorAt, delete e.phases[t.phase_id], kl(e, t.phase_id, s)), e.phases[s] = r, e.instanceOfPhase[t.phase_id] = s, r.phaseId = t.phase_id, r;
}
function rs(e, t, s, n, r, i) {
  e.arrows.push({
    id: t.event_id,
    cursor: t.cursor,
    at: Date.parse(t.recorded_at) || 0,
    kind: t.kind,
    from: s,
    to: n,
    text: r,
    dashed: i,
    failed: t.kind === "phase_end" && t.status === "fail"
  });
}
function Hl(e, t, s) {
  if (t.kind === "progress") {
    t.message && rs(e, t, s, s, t.message, !1);
    return;
  }
  if (t.kind !== "tool_call" && t.kind !== "tool_result" && t.kind !== "message")
    return;
  const n = t.kind === "message" && t.source_instance && t.target_instance;
  rs(
    e,
    t,
    n ? t.source_instance : s,
    n ? t.target_instance : s,
    t.message,
    t.kind === "tool_result"
  );
}
function jl(e, t) {
  if (!e || !t) return "";
  const s = Math.max(0, t - e);
  return s < 1e3 ? `${Math.round(s)} ms` : `${(s / 1e3).toFixed(1)}s`;
}
function Bl(e, t) {
  var i;
  const s = Date.parse(t.recorded_at) || 0, n = Nl(e, t);
  if (!n) {
    t.kind === "error" && t.message && (e.recordedError = { detail: t.message, recorded_at: t.recorded_at, agent: "" });
    return;
  }
  let r;
  if (t.kind === "bound" ? r = Ll(e, t) : ((i = e.phases)[n] ?? (i[n] = ni(t, n)), r = e.phases[n]), t.attempt !== null && t.attempt !== void 0 && (r.attempt = t.attempt), Hl(e, t, r.instanceId), t.kind === "constructed" ? (r.constructed = !0, r.className = t.message) : t.kind === "purpose" ? r.purpose = t.message : t.kind === "cleanup" ? (r.cleanup = t.message, !r.started && r.outcome === null && (r.abandoned = !0)) : t.kind === "error" && (r.error = t.message, r.errorAt = t.recorded_at), r.outcome !== null || r.abandoned) {
    qt(e);
    return;
  }
  if (t.kind === "phase_end" && t.status && t.status !== "running") {
    r.outcome = t.status, r.endedAt = s, r.started = !0, rs(
      e,
      t,
      r.instanceId,
      Us,
      [t.status, jl(r.startedAt, s), r.error].filter(Boolean).join(" · "),
      !0
    ), qt(e);
    return;
  }
  if (t.kind === "waiting" ? (r.waitDeadlineAt = t.deadline_at ? Date.parse(t.deadline_at) : null, r.waitReason = t.message, r.lastProgressAt = s) : Fl.has(t.kind) && (r.waitDeadlineAt = null, r.waitReason = "", r.lastProgressAt = s), (t.kind === "phase_start" || t.kind === "bound") && !r.started) {
    r.started = !0, r.startedAt = s, t.kind === "phase_start" && (r.phaseId = t.phase_id), rs(e, t, Us, r.instanceId, r.name, !1), qt(e);
    return;
  }
  qt(e);
}
function Wl(e) {
  const t = [e.run_id, e.phase_name, e.kind].filter(Boolean).join(" ");
  return `${e.recorded_at} [${t}] ${e.message}`;
}
function Ul(e, t) {
  var i, o, l, c;
  const s = t.events.filter((f) => !e.seen[f.event_id]), n = t.runs.some((f) => {
    var p, g, w, R, I, U;
    const d = e.runs[f.run_id];
    return !d || d.status !== f.status || d.endedAt !== f.ended_at || ((p = d.failure) == null ? void 0 : p.detail) !== ((g = f.failure) == null ? void 0 : g.detail) || ((w = d.failure) == null ? void 0 : w.recorded_at) !== ((R = f.failure) == null ? void 0 : R.recorded_at) || ((I = d.failure) == null ? void 0 : I.agent) !== ((U = f.failure) == null ? void 0 : U.agent);
  });
  if (s.length === 0 && !n) return e;
  const r = structuredClone(e);
  for (const f of t.runs) {
    (i = r.runs)[o = f.run_id] ?? (i[o] = Kn(f));
    const d = r.runs[f.run_id];
    d.status = f.status, d.endedAt = f.ended_at, d.failure = f.failure, d.executionHost = f.execution_host ?? d.executionHost;
  }
  for (const f of s.sort((d, p) => d.cursor - p.cursor)) {
    r.seen[f.event_id] = !0, r.maxCursor = Math.max(r.maxCursor, f.cursor), (l = r.runs)[c = f.run_id] ?? (l[c] = Kn({
      run_id: f.run_id,
      adw_name: f.adw_name,
      status: "running",
      started_at: f.recorded_at,
      ended_at: null,
      execution_host: f.execution_host ?? null
    }));
    const d = r.runs[f.run_id];
    Bl(d, f), r.logs.push({
      cursor: f.cursor,
      eventId: f.event_id,
      runId: f.run_id,
      phaseId: f.phase_id,
      instanceId: f.instance_id,
      recordedAt: f.recorded_at,
      kind: f.kind,
      text: Wl(f)
    });
  }
  return r.logs.sort((f, d) => f.cursor - d.cursor), r.logs.length > Vn && r.logs.splice(0, r.logs.length - Vn), r;
}
function ri(e) {
  return [
    e.adw_id,
    e.task_id,
    e.bridge_task_id,
    e.request_id
  ].filter(Boolean);
}
function Vl(e) {
  return [...new Set(e.map((t) => t.agent).filter(Boolean))].sort();
}
function Kl(e, t) {
  return !(t.agent && e.agent !== t.agent || t.runId && !ri(e).includes(t.runId));
}
function Gl(e, t) {
  return {
    key: `${t}:${e.at}:${e.kind}:${e.source}`,
    at: e.at,
    machine: e.machine,
    agent: e.agent,
    kind: e.kind,
    state: e.state,
    text: e.message,
    ids: ri(e).join(" · ")
  };
}
function ql(e, t) {
  return e.filter((s) => Kl(s, t)).map((s, n) => Gl(s, n));
}
function Jl(e) {
  for (let t = e.length - 1; t >= 0; t -= 1)
    if (e[t].kind === "status") return e[t].state;
  return "";
}
const zl = {
  idle: "Idle -- no ADW run recorded yet",
  live: "Live",
  completed: "Completed",
  pinned: "Pinned after failure"
}, ii = {
  waiting: "Waiting",
  running: "Running",
  stalled: "Stalled",
  fail: "Fail",
  pass: "Pass"
};
function Vs(e, t) {
  if (!e) return "";
  const s = Math.max(0, Math.round((t - e) / 1e3));
  return s >= 60 ? `${Math.floor(s / 60)}m ${s % 60}s` : `${s}s`;
}
function Yl(e, t, s, n, r, i) {
  let o = "waiting", l = "";
  if (e.outcome === "pass" || e.outcome === "fail")
    o = e.outcome, l = [Vs(e.startedAt, e.endedAt), e.error].filter(Boolean).join(" -- ");
  else if (e.abandoned)
    l = "never executed";
  else if (!e.started)
    l = "constructed, not started";
  else if (t.status !== "running")
    o = "stalled", l = t.status === "interrupted" ? "process ended without recording an outcome; no cleanup recorded" : `run ended (${t.status}) without an outcome for this phase`;
  else {
    const c = r.evaluate(
      {
        started: e.started,
        terminal: si(e),
        lastProgressAt: e.lastProgressAt,
        waitDeadlineAt: e.waitDeadlineAt,
        waitReason: e.waitReason
      },
      s,
      n
    );
    o = c ? "stalled" : e.waitDeadlineAt !== null ? "waiting" : "running", l = [
      Vs(e.startedAt, s),
      (c == null ? void 0 : c.reason) ?? e.waitReason
    ].filter(Boolean).join(" -- ");
  }
  return {
    instanceId: e.instanceId,
    name: e.name,
    attempt: e.attempt,
    status: o,
    statusLabel: ii[o],
    detail: l,
    purpose: e.purpose,
    selected: i
  };
}
const Xl = {
  running: "running",
  success: "pass",
  fail: "fail",
  interrupted: "stalled"
};
function gs(e) {
  return !!e.failure || e.status === "fail";
}
function oi(e) {
  return gs(e) && !Object.values(e.phases).some((t) => t.outcome === "fail");
}
function Zl(e, t) {
  const s = gs(e) ? "fail" : Xl[e.status] ?? "waiting", n = Date.parse(e.startedAt) || 0, r = e.endedAt && Date.parse(e.endedAt) || t;
  return {
    instanceId: Us,
    kind: "runner",
    name: e.adwName,
    attempt: null,
    status: s,
    statusLabel: oi(e) ? "Run failed" : ii[s],
    detail: Vs(n, r),
    purpose: `ADW run ${e.runId}: starts each phase and receives its outcome`,
    selected: !1
  };
}
function Ql(e, t) {
  if (!e || !t) return "";
  const s = Math.max(0, t - e);
  return s >= 1e4 ? `+${(s / 1e3).toFixed(1)} s` : `+${s} ms`;
}
function ea(e, t, s, n, r) {
  var p;
  if (!e) return { runId: "", columns: [], rows: [] };
  const i = e.visible.map((g) => e.phases[g]).filter(Boolean).map((g) => ({
    ...Yl(
      g,
      e,
      t,
      s,
      n,
      g.instanceId === r
    ),
    kind: "phase"
  }));
  if (i.length === 0 && !gs(e)) return { runId: e.runId, columns: [], rows: [] };
  const o = [Zl(e, t), ...i], l = new Map(
    o.map((g, w) => [g.instanceId, w])
  ), c = Date.parse(e.startedAt) || (((p = e.arrows[0]) == null ? void 0 : p.at) ?? 0), d = e.arrows.filter((g) => l.has(g.from) && l.has(g.to)).sort((g, w) => g.cursor - w.cursor).map((g) => ({
    id: g.id,
    from: l.get(g.from),
    to: l.get(g.to),
    text: g.text,
    dashed: g.dashed,
    failed: g.failed,
    kind: g.kind,
    elapsed: Ql(c, g.at)
  }));
  for (const g of o) {
    if (g.kind === "runner") {
      g.activeFrom = d.length ? 0 : null, g.activeTo = e.status === "running" ? null : d.length - 1;
      continue;
    }
    const w = l.get(g.instanceId), R = d.findIndex((L) => L.to === w || L.from === w), I = d.findIndex(
      (L) => L.kind === "phase_end" && L.from === w
    ), U = e.phases[g.instanceId];
    g.activeFrom = U != null && U.started && R >= 0 ? R : null, g.activeTo = I >= 0 ? I : null;
  }
  return { runId: e.runId, columns: o, rows: d };
}
function ta(e) {
  const t = e.replace(/\.py$/, "").replace(/^adw_/, "").replace(/^(interface|op)_/, "").replace(/_/g, " ").trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "An ADW";
}
function sa(e) {
  if (!e) return "No ADW has run yet -- the next one started will show here";
  const t = ta(e.adwName), s = e.visible.map((f) => e.phases[f]).filter(Boolean), n = s.length, i = s.filter((f) => f.started && !si(f)).at(-1), o = s.find((f) => f.outcome === "fail"), l = (f) => `step ${s.indexOf(f) + 1} of ${n}, ${f.name.replace(/_/g, " ")}`, c = (f) => `${f} step${f === 1 ? "" : "s"}`;
  switch (gs(e) ? "fail" : e.status) {
    case "running":
      return i ? `Running now: ${t} -- ${l(i)}` : n === 0 ? `Running now: ${t} -- starting up` : `Running now: ${t} -- between steps, ${s.filter((f) => f.outcome).length} of ${n} done`;
    case "success":
      return `Finished: ${t} -- all ${c(n)} passed`;
    case "fail":
      return o ? `Failed: ${t} -- stopped at ${l(o)}` : `Failed: ${t} -- after ${c(n)}`;
    case "interrupted":
      return i ? `Stopped: ${t} -- its process ended during ${l(i)}` : `Stopped: ${t} -- its process ended without finishing`;
    default:
      return `${t} -- ${c(n)}`;
  }
}
function na(e, t, s, n) {
  var l;
  const r = s.mode === "phase" ? (l = n.runs[s.runId]) == null ? void 0 : l.phases[s.instanceId] : void 0, i = e && s.mode === "all" && oi(e) ? e.failure ?? e.recordedError ?? { detail: "", recorded_at: e.endedAt, agent: "" } : void 0;
  return {
    failureDetail: e && (r == null ? void 0 : r.outcome) === "fail" ? [
      r.errorAt || (r.endedAt ? new Date(r.endedAt).toISOString() : ""),
      e.runId,
      e.adwName,
      r.name,
      r.error || "No step error detail was recorded."
    ].filter(Boolean).join(" · ") : e && i ? [
      i.recorded_at || e.endedAt,
      e.runId,
      e.adwName,
      i.agent,
      i.detail || "No run failure reason was recorded."
    ].filter(Boolean).join(" · ") : "",
    headline: sa(e),
    modeLabel: zl[t],
    filterLabel: s.mode === "all" ? "All events" : `Run ${s.runId} -- phase ${(r == null ? void 0 : r.name) ?? s.instanceId} (${s.instanceId}${r != null && r.attempt ? `, attempt ${r.attempt}` : ""})`,
    clearLabel: e ? `Clear displayed logs for ${e.runId}` : "Clear displayed logs",
    clearDisabledReason: e ? "" : "No ADW run is selected, so there is nothing run-scoped to clear."
  };
}
class ra {
  constructor(t) {
    N(this, "state", Dl());
    N(this, "selected", { runId: null, pinReleased: !1 });
    N(this, "filter", { mode: "all" });
    N(this, "connection", { status: "connecting" });
    N(this, "timeoutSeconds", 120);
    N(this, "lastDelayMs", null);
    N(this, "renderError", "");
    N(this, "dadsComputerOnly", !1);
    N(this, "supervisorEvents", []);
    N(this, "supervisorGaps", []);
    N(this, "supervisorError", "");
    N(this, "supervisorMachine", "");
    N(this, "supervisorAgent", "");
    N(this, "supervisorCorrelate", !1);
    N(this, "unsubscribeSupervisor", null);
    N(this, "tick", null);
    N(this, "unsubscribe", null);
    N(this, "listeners", /* @__PURE__ */ new Set());
    this.deps = t;
  }
  start() {
    var s, n;
    this.unsubscribe = this.deps.source.subscribe({
      onPage: (r) => this.onPage(r),
      onConnection: (r) => {
        this.connection = r, this.publish();
      }
    }), this.deps.source.start(), this.unsubscribeSupervisor = ((s = this.deps.supervisor) == null ? void 0 : s.subscribe({
      onPage: (r) => this.onSupervisorPage(r),
      onConnection: (r) => {
        this.supervisorError = r.status === "disconnected" || r.status === "degraded" ? r.reason : "", this.publish();
      }
    })) ?? null, (n = this.deps.supervisor) == null || n.start();
    const t = () => {
      this.publish(), this.tick = this.deps.timer.set(t, this.deps.tickMs ?? 1e3);
    };
    this.tick = this.deps.timer.set(t, this.deps.tickMs ?? 1e3);
  }
  /** The view came into sight: catch up now rather than on the slow cadence. */
  wake() {
    var t;
    this.deps.source.wake(), (t = this.deps.supervisor) == null || t.wake();
  }
  dispose() {
    var t, s, n;
    this.deps.source.stop(), (t = this.unsubscribe) == null || t.call(this), (s = this.deps.supervisor) == null || s.stop(), (n = this.unsubscribeSupervisor) == null || n.call(this), this.deps.timer.clear(this.tick), this.deps.legacy.setVisible(!0), this.listeners.clear();
  }
  subscribe(t) {
    return this.listeners.add(t), t(this.view()), () => {
      this.listeners.delete(t);
    };
  }
  selectPhase(t) {
    this.selected.runId && (this.filter = { mode: "phase", runId: this.selected.runId, instanceId: t }, this.publish());
  }
  allEvents() {
    this.filter = { mode: "all" }, this.publish();
  }
  followLive() {
    this.follow(this.deps.selection.followLive(this.selected, this.runs())), this.publish();
  }
  toggleDadsComputerOnly() {
    this.dadsComputerOnly = !this.dadsComputerOnly;
    const t = this.selected.runId ? this.state.runs[this.selected.runId] : void 0;
    this.dadsComputerOnly && t && !Ts(t) && (this.selected = { runId: null, pinReleased: !1 }, this.filter = { mode: "all" }), this.follow(this.deps.selection.select(this.selected, this.runs())), this.publish();
  }
  /** Point the supervisor pane at another machine. Never touches the run's own events. */
  selectSupervisorMachine(t) {
    var s;
    t !== this.supervisorMachine && (this.supervisorMachine = t, this.supervisorEvents = [], this.supervisorGaps = [], this.supervisorAgent = "", (s = this.deps.supervisor) == null || s.setMachine(t), this.publish());
  }
  selectSupervisorAgent(t) {
    this.supervisorAgent = t, this.publish();
  }
  /** Show only the records that carry the selected run's id. Off by default. */
  toggleSupervisorCorrelation() {
    this.supervisorCorrelate = !this.supervisorCorrelate, this.publish();
  }
  /** Clears the run's terminal view only; supervisor and audit records are never removed. */
  clearSelectedRun() {
    this.selected.runId && (Rl(this.state, this.selected.runId, this.deps.cleared), this.publish());
  }
  reportRenderError(t) {
    this.renderError = t, this.publish();
  }
  runs() {
    return Object.values(this.state.runs).filter((t) => !this.dadsComputerOnly || Ts(t)).map((t) => ({
      runId: t.runId,
      status: t.status,
      startedAt: t.startedAt
    }));
  }
  onSupervisorPage(t) {
    var s, n;
    (n = (s = this.deps.clock).align) == null || n.call(s, t.server_now), this.supervisorEvents = t.supervisor_events, this.supervisorGaps = t.gaps, this.publish();
  }
  supervisorView(t) {
    const s = this.supervisorCorrelate && t !== null, n = ql(this.supervisorEvents, {
      agent: this.supervisorAgent,
      runId: s ? t : null
    });
    return {
      available: this.deps.supervisor !== void 0,
      machine: this.supervisorMachine,
      machines: this.deps.machines ?? [""],
      agents: Vl(this.supervisorEvents),
      agent: this.supervisorAgent,
      correlate: this.supervisorCorrelate,
      correlateLabel: t ? `Only records for run ${t}` : "Only records for the selected run (no run selected)",
      lines: n,
      total: this.supervisorEvents.length,
      gaps: this.supervisorGaps,
      error: this.supervisorError,
      awake: Jl(this.supervisorEvents)
    };
  }
  follow(t) {
    t.runId !== this.selected.runId && (this.filter = { mode: "all" }), this.selected = t;
  }
  onPage(t) {
    var n, r;
    (r = (n = this.deps.clock).align) == null || r.call(n, t.server_now), this.timeoutSeconds = t.stall_timeout_seconds;
    const s = this.state;
    if (this.state = Ul(this.state, t), !t.bootstrap && this.state !== s && t.events.length > 0) {
      const i = Date.parse(
        t.events[t.events.length - 1].recorded_at
      );
      Number.isNaN(i) || (this.lastDelayMs = Math.max(0, this.deps.clock.now() - i));
    }
    this.follow(this.deps.selection.select(this.selected, this.runs())), this.publish();
  }
  view() {
    const t = this.selected.runId ? this.state.runs[this.selected.runId] : void 0, s = this.deps.selection.mode(this.selected, this.runs()), n = this.filter.mode === "phase" && this.filter.runId === (t == null ? void 0 : t.runId) ? this.filter.instanceId : null, r = this.deps.renderer.render(
      ea(
        t,
        this.deps.clock.now(),
        this.timeoutSeconds * 1e3,
        this.deps.stall,
        n
      )
    ), i = Object.values(this.state.runs), o = this.dadsComputerOnly ? i.filter(Ts) : i;
    return {
      runId: (t == null ? void 0 : t.runId) ?? null,
      adwName: (t == null ? void 0 : t.adwName) ?? "",
      runStatus: t != null && t.failure ? "fail" : (t == null ? void 0 : t.status) ?? null,
      mode: s,
      diagram: r.model,
      lines: Ol(this.state, this.filter, this.deps.cleared),
      phaseSelected: this.filter.mode === "phase",
      connection: this.connection,
      renderError: r.error || this.renderError,
      stallTimeoutSeconds: this.timeoutSeconds,
      lastDelayMs: this.lastDelayMs,
      dadsComputerOnly: this.dadsComputerOnly,
      dadsComputerFilterAvailable: i.some(Ml),
      dadsComputerVisibleRuns: o.length,
      supervisor: this.supervisorView((t == null ? void 0 : t.runId) ?? null),
      ...na(t, s, this.filter, this.state)
    };
  }
  publish() {
    this.deps.legacy.setVisible(this.filter.mode === "all");
    const t = this.view();
    for (const s of this.listeners) s(t);
  }
}
function ia(e, t) {
  return e.startedAt.localeCompare(t.startedAt) || e.runId.localeCompare(t.runId);
}
class oa {
  select(t, s) {
    const n = [...s].sort(ia).at(-1);
    return n ? n.runId === t.runId ? t : { runId: n.runId, pinReleased: !1 } : { runId: null, pinReleased: !1 };
  }
  followLive(t, s) {
    return this.select(t, s);
  }
  mode(t, s) {
    const n = s.find((r) => r.runId === t.runId);
    return n ? n.status === "running" ? "live" : "completed" : "idle";
  }
}
function Ms(e) {
  return `${Math.max(0, Math.round(e / 1e3))}s`;
}
class la {
  evaluate(t, s, n) {
    if (!t.started || t.terminal) return null;
    if (t.waitDeadlineAt !== null) {
      const i = s - t.waitDeadlineAt;
      return i > 0 ? {
        reason: `wait deadline passed ${Ms(i)} ago: ${t.waitReason}`
      } : null;
    }
    const r = s - t.lastProgressAt;
    return r > n ? {
      reason: `no progress for ${Ms(r)} (timeout ${Ms(n)})`
    } : null;
  }
}
class Gn {
  async getJSON(t) {
    const s = await fetch(t, { cache: "no-store" });
    if (!s.ok) throw new Error(`HTTP ${s.status} from ${t}`);
    return s.json();
  }
}
class aa {
  set(t, s) {
    return window.setTimeout(t, s);
  }
  clear(t) {
    window.clearTimeout(t);
  }
}
class ca {
  constructor() {
    N(this, "offset", 0);
  }
  align(t) {
    const s = Date.parse(t);
    Number.isNaN(s) || (this.offset = s - Date.now());
  }
  now() {
    return Date.now() + this.offset;
  }
}
class ua {
  constructor(t = "adwDebugger.clearedThrough.v1") {
    N(this, "marks", {});
    this.key = t;
    try {
      this.marks = JSON.parse(localStorage.getItem(this.key) ?? "{}") ?? {};
    } catch {
      this.marks = {};
    }
  }
  get(t) {
    return this.marks[t] ?? 0;
  }
  set(t, s) {
    this.marks[t] = s;
    try {
      localStorage.setItem(this.key, JSON.stringify(this.marks));
    } catch {
    }
  }
}
class fa {
  constructor(t) {
    this.node = t;
  }
  setVisible(t) {
    this.node && (this.node.style.display = t ? "" : "none");
  }
}
class da {
  constructor(t, s, n) {
    N(this, "listeners", /* @__PURE__ */ new Set());
    N(this, "cursor", null);
    N(this, "handle", null);
    N(this, "running", !1);
    N(this, "inflight", !1);
    N(this, "failures", 0);
    this.http = t, this.timer = s, this.options = n;
  }
  subscribe(t) {
    return this.listeners.add(t), () => {
      this.listeners.delete(t);
    };
  }
  start() {
    this.running || (this.running = !0, this.emit({ status: "connecting" }), this.poll());
  }
  stop() {
    this.running = !1, this.timer.clear(this.handle), this.handle = null;
  }
  wake() {
    !this.running || this.inflight || (this.timer.clear(this.handle), this.poll());
  }
  emit(t) {
    for (const s of this.listeners) s.onConnection(t);
  }
  schedule() {
    if (!this.running) return;
    const t = this.failures > 0 ? Math.min(
      this.options.retryStepMs * this.failures,
      this.options.retryMaxMs
    ) : this.options.isActive() ? this.options.activeMs : this.options.idleMs;
    this.handle = this.timer.set(() => void this.poll(), t);
  }
  async poll() {
    if (!(this.inflight || !this.running)) {
      this.inflight = !0;
      try {
        const t = this.cursor === null ? this.options.url : `${this.options.url}${this.options.url.includes("?") ? "&" : "?"}after=${this.cursor}`, s = await this.http.getJSON(t);
        if (!this.running) return;
        if (this.failures = 0, s.ok) {
          this.cursor = Math.max(this.cursor ?? 0, s.cursor), this.emit({ status: "connected" });
          for (const n of this.listeners) n.onPage(s);
        } else
          this.emit({
            status: "degraded",
            reason: s.error || "the feed could not read the trace database"
          });
      } catch (t) {
        this.failures += 1, this.emit({
          status: "disconnected",
          attempts: this.failures,
          reason: t instanceof Error ? t.message : String(t)
        });
      } finally {
        this.inflight = !1, this.schedule();
      }
    }
  }
}
class ha {
  constructor() {
    N(this, "lastGood", { runId: "", columns: [], rows: [] });
  }
  render(t) {
    try {
      const s = /* @__PURE__ */ new Set();
      for (const n of t.columns) {
        if (!n.instanceId || s.has(n.instanceId))
          throw new Error(
            `duplicate or empty phase instance id "${n.instanceId}"`
          );
        s.add(n.instanceId);
      }
      for (const n of t.rows)
        if (!t.columns[n.from] || !t.columns[n.to])
          throw new Error(
            `arrow ${n.id} points at a column that is not on screen`
          );
      return this.lastGood = t, { model: t, error: "" };
    } catch (s) {
      return {
        model: this.lastGood,
        error: s instanceof Error ? s.message : String(s)
      };
    }
  }
}
class pa {
  constructor(t, s, n) {
    N(this, "listeners", /* @__PURE__ */ new Set());
    N(this, "machine", "");
    N(this, "handle", null);
    N(this, "running", !1);
    N(this, "inflight", !1);
    N(this, "failures", 0);
    N(this, "generation", 0);
    this.http = t, this.timer = s, this.options = n;
  }
  subscribe(t) {
    return this.listeners.add(t), () => {
      this.listeners.delete(t);
    };
  }
  start() {
    this.running || (this.running = !0, this.emit({ status: "connecting" }), this.poll());
  }
  stop() {
    this.running = !1, this.timer.clear(this.handle), this.handle = null;
  }
  wake() {
    !this.running || this.inflight || (this.timer.clear(this.handle), this.poll());
  }
  setMachine(t) {
    t !== this.machine && (this.machine = t, this.generation += 1, this.failures = 0, this.emit({ status: "connecting" }), this.running && (this.timer.clear(this.handle), this.inflight = !1, this.poll()));
  }
  emit(t) {
    for (const s of this.listeners) s.onConnection(t);
  }
  schedule() {
    if (!this.running) return;
    const t = this.failures > 0 ? Math.min(
      this.options.retryStepMs * this.failures,
      this.options.retryMaxMs
    ) : this.options.isActive() ? this.options.activeMs : this.options.idleMs;
    this.handle = this.timer.set(() => void this.poll(), t);
  }
  urlFor() {
    return this.machine ? `${this.options.url}${this.options.url.includes("?") ? "&" : "?"}machine=${encodeURIComponent(this.machine)}` : this.options.url;
  }
  async poll() {
    if (this.inflight || !this.running) return;
    this.inflight = !0;
    const t = this.generation;
    try {
      const s = await this.http.getJSON(this.urlFor());
      if (!this.running || t !== this.generation) return;
      if (this.failures = 0, s.ok) {
        this.emit({ status: "connected" });
        for (const n of this.listeners) n.onPage(s);
      } else
        this.emit({
          status: "degraded",
          reason: s.error || "the supervisor records could not be read"
        });
    } catch (s) {
      if (t !== this.generation) return;
      this.failures += 1, this.emit({
        status: "disconnected",
        attempts: this.failures,
        reason: s instanceof Error ? s.message : String(s)
      });
    } finally {
      t === this.generation && (this.inflight = !1, this.schedule());
    }
  }
}
const ga = { class: "adwdbg-log" }, ma = { class: "adwdbg-log-head" }, ba = { class: "adwdbg-log-label" }, _a = {
  key: 0,
  class: "adwdbg-log-line adwdbg-failure-detail"
}, va = {
  key: 0,
  class: "adwdbg-log-empty"
}, wa = ["data-kind", "data-run"], ya = /* @__PURE__ */ Fe({
  __name: "LogPane",
  props: {
    lines: {},
    label: {},
    tall: { type: Boolean },
    failureDetail: {}
  },
  setup(e) {
    const t = e, s = ut(null), n = ut(!0);
    function r() {
      const i = s.value;
      i && (n.value = i.scrollHeight - i.scrollTop - i.clientHeight <= 8);
    }
    return zt(() => t.lines.length, async () => {
      n.value && (await yr(), s.value && (s.value.scrollTop = s.value.scrollHeight));
    }, { immediate: !0 }), (i, o) => ($(), O("div", ga, [
      C("div", ma, [
        C("span", ba, M(i.label), 1),
        C("span", null, M(i.lines.length) + " line" + M(i.lines.length === 1 ? "" : "s") + M(n.value ? "" : " · paused (scroll to bottom to follow)"), 1)
      ]),
      i.failureDetail ? ($(), O("div", _a, M(i.failureDetail), 1)) : te("", !0),
      C("div", {
        ref_key: "host",
        ref: s,
        class: Je(["adwdbg-log-lines", { "adwdbg-log-tall": i.tall }]),
        role: "log",
        onScroll: r
      }, [
        i.lines.length === 0 ? ($(), O("div", va, "No ADW events to show.")) : te("", !0),
        ($(!0), O(J, null, _e(i.lines, (l) => ($(), O("div", {
          key: l.eventId,
          class: "adwdbg-log-line",
          "data-kind": l.kind,
          "data-run": l.runId
        }, M(l.text), 9, wa))), 128))
      ], 34)
    ]));
  }
}), At = 78, Sa = 170, Ft = 40, fn = 22, Os = 11;
function Ks(e, t) {
  return (e + 0.5) / Math.max(1, t) * 100;
}
function xa(e) {
  return 100 / Math.max(1, e);
}
function is(e) {
  return fn + e * Ft + Ft * 0.62;
}
function li(e) {
  return fn * 2 + Math.max(1, e) * Ft;
}
function Aa(e, t, s) {
  const n = is(e) - Os, r = t === null ? li(s) - fn / 2 : is(Math.max(e, t)) + Os;
  return { top: n, height: Math.max(Os * 2, r - n) };
}
function Ia(e, t) {
  return e === t ? "self" : e < t ? "right" : "left";
}
const Ca = ["data-status"], $a = /* @__PURE__ */ Fe({
  __name: "ActivationBar",
  props: {
    from: {},
    to: {},
    rows: {},
    status: {}
  },
  setup(e) {
    const t = e, s = rt(() => Aa(t.from, t.to, t.rows));
    return (n, r) => ($(), O("span", {
      class: Je(["sd-bar", { "sd-bar-open": n.to === null }]),
      "data-status": n.status,
      style: ge({ top: `${s.value.top}px`, height: `${s.value.height}px` })
    }, null, 14, Ca));
  }
}), Ea = ["data-lifeline"], Ta = /* @__PURE__ */ Fe({
  __name: "Lifeline",
  props: {
    column: {},
    centre: {},
    rows: {}
  },
  setup(e) {
    return (t, s) => ($(), O("div", {
      class: "sd-lifeline-track",
      "data-lifeline": t.column.instanceId,
      style: ge({ left: `${t.centre}%` })
    }, [
      s[0] || (s[0] = C("span", { class: "sd-lifeline" }, null, -1)),
      t.column.activeFrom !== null && t.column.activeFrom !== void 0 ? ($(), Ve($a, {
        key: 0,
        from: t.column.activeFrom,
        to: t.column.activeTo ?? null,
        rows: t.rows,
        status: t.column.status
      }, null, 8, ["from", "to", "rows", "status"])) : te("", !0)
    ], 12, Ea));
  }
}), Ma = ["data-kind", "data-status", "data-row"], Oa = ["title"], Ra = {
  key: 1,
  class: "sd-label-text"
}, Da = /* @__PURE__ */ Fe({
  __name: "MessageArrow",
  props: {
    row: {},
    index: {},
    count: {}
  },
  emits: ["select"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = rt(() => Ia(s.row.from, s.row.to)), i = rt(() => {
      const o = `${is(s.index) - Ft * 0.62}px`, l = `${Ft}px`, c = Ks(s.row.from, s.count);
      if (r.value === "self") {
        const d = s.row.from === s.count - 1 ? 0.46 : 0.92;
        return { top: o, height: l, left: `${c}%`, width: `${xa(s.count) * d}%` };
      }
      const f = Ks(s.row.to, s.count);
      return { top: o, height: l, left: `${Math.min(c, f)}%`, width: `${Math.abs(f - c)}%` };
    });
    return (o, l) => ($(), O("div", {
      class: Je(["sd-message", [`sd-${r.value}`, { "sd-dashed": o.row.dashed }]]),
      "data-kind": o.row.kind,
      "data-status": o.row.failed ? "fail" : void 0,
      "data-row": o.index,
      style: ge(i.value)
    }, [
      C("div", {
        class: "sd-label",
        title: o.row.text
      }, [
        o.row.failed ? ($(), O("button", {
          key: 0,
          class: "sd-label-text sd-failed-arrow",
          type: "button",
          onClick: l[0] || (l[0] = (c) => n("select"))
        }, M(o.row.text), 1)) : ($(), O("span", Ra, M(o.row.text), 1))
      ], 8, Oa),
      C("div", {
        class: "sd-line",
        "aria-hidden": "true",
        onClick: l[1] || (l[1] = (c) => o.row.failed && n("select"))
      }, l[2] || (l[2] = [
        C("span", { class: "sd-head" }, null, -1)
      ]))
    ], 14, Ma));
  }
}), Pa = ["data-status", "data-instance", "data-edge", "data-participant", "title", "aria-pressed"], ka = { class: "sd-name" }, Fa = { class: "sd-status" }, qn = /* @__PURE__ */ Fe({
  __name: "ParticipantBox",
  props: {
    column: {},
    edge: {}
  },
  emits: ["select"],
  setup(e, { emit: t }) {
    const s = e, n = t;
    function r() {
      return [s.column.purpose, s.column.detail, s.column.instanceId].filter(Boolean).join(`
`);
    }
    return (i, o) => ($(), O("button", {
      type: "button",
      class: Je(["sd-box", { "sd-selected": i.column.selected, "sd-runner": i.column.kind === "runner" }]),
      "data-status": i.column.status,
      "data-instance": i.column.instanceId,
      "data-edge": i.edge,
      "data-participant": i.column.kind ?? "phase",
      title: r(),
      "aria-pressed": i.column.selected,
      onClick: o[0] || (o[0] = (l) => n("select", i.column))
    }, [
      C("span", ka, [
        ve(M(i.column.name), 1),
        i.column.attempt && i.column.attempt > 1 ? ($(), O(J, { key: 0 }, [
          ve(" · attempt " + M(i.column.attempt), 1)
        ], 64)) : te("", !0)
      ]),
      C("span", Fa, [
        ve(M(i.column.statusLabel), 1),
        i.column.detail ? ($(), O(J, { key: 0 }, [
          ve(" · " + M(i.column.detail), 1)
        ], 64)) : te("", !0)
      ])
    ], 10, Pa));
  }
}), Na = /* @__PURE__ */ Fe({
  __name: "TimeAxis",
  props: {
    rows: {}
  },
  setup(e) {
    return (t, s) => ($(), O("div", {
      class: "sd-axis",
      style: ge({ width: `${We(At)}px` }),
      "aria-hidden": "true"
    }, [
      ($(!0), O(J, null, _e(t.rows, (n, r) => ($(), O("span", {
        key: n.id,
        class: "sd-tick",
        style: ge({ top: `${We(is)(r)}px` })
      }, M(n.elapsed), 5))), 128))
    ], 4));
  }
}), La = { class: "sd" }, Ha = { class: "sd-tools" }, ja = { class: "sd-zoom-value" }, Ba = { class: "sd-hint" }, Wa = { class: "sd-frozen" }, Ua = /* @__PURE__ */ Fe({
  __name: "SequenceDiagram",
  props: {
    model: {},
    hint: { default: "Click a phase box to filter the events below; click the ADW box for all events." }
  },
  emits: ["phase-click", "runner-click"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = ut(1), i = ut(null), o = ut(null), l = ut(!1);
    let c = null;
    Tr(() => {
      typeof IntersectionObserver > "u" || !i.value || !o.value || (c = new IntersectionObserver(([w]) => {
        l.value = w.isIntersecting;
      }, { root: i.value }), c.observe(o.value));
    }), ln(() => c == null ? void 0 : c.disconnect());
    const f = rt(() => Math.max(1, s.model.columns.length)), d = rt(() => s.model.rows.length), p = rt(() => `${At + f.value * Sa}px`);
    function g(w) {
      w.kind === "runner" ? n("runner-click") : n("phase-click", w.instanceId);
    }
    return (w, R) => ($(), O("div", La, [
      C("div", Ha, [
        C("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom out",
          onClick: R[0] || (R[0] = (I) => r.value = Math.max(0.4, r.value - 0.1))
        }, "-"),
        C("span", ja, M(Math.round(r.value * 100)) + "%", 1),
        C("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom in",
          onClick: R[1] || (R[1] = (I) => r.value = Math.min(2, r.value + 0.1))
        }, "+"),
        C("button", {
          type: "button",
          class: "sd-zoom",
          onClick: R[2] || (R[2] = (I) => r.value = 1)
        }, "Reset"),
        C("span", Ba, M(w.hint), 1)
      ]),
      C("div", {
        ref_key: "scroller",
        ref: i,
        class: "sd-scroll"
      }, [
        C("div", {
          class: "sd-canvas",
          style: ge({ zoom: r.value, minWidth: p.value })
        }, [
          C("div", Wa, [
            C("div", {
              class: Je(["sd-titles sd-titles-top", { "sd-pinned": !l.value }]),
              style: ge({ paddingLeft: `${We(At)}px` })
            }, [
              ($(!0), O(J, null, _e(w.model.columns, (I) => ($(), Ve(qn, {
                key: I.instanceId,
                column: I,
                edge: "top",
                onSelect: g
              }, null, 8, ["column"]))), 128))
            ], 6),
            C("div", {
              class: "sd-body",
              style: ge({ height: `${We(li)(d.value)}px` })
            }, [
              ye(Na, {
                rows: w.model.rows
              }, null, 8, ["rows"]),
              C("div", {
                class: "sd-plot",
                style: ge({ left: `${We(At)}px` })
              }, [
                ($(!0), O(J, null, _e(w.model.columns, (I, U) => ($(), Ve(Ta, {
                  key: I.instanceId,
                  column: I,
                  centre: We(Ks)(U, f.value),
                  rows: d.value
                }, null, 8, ["column", "centre", "rows"]))), 128)),
                ($(!0), O(J, null, _e(w.model.rows, (I, U) => ($(), Ve(Da, {
                  key: I.id,
                  row: I,
                  index: U,
                  count: f.value,
                  onSelect: (L) => g(w.model.columns[I.from])
                }, null, 8, ["row", "index", "count", "onSelect"]))), 128))
              ], 4)
            ], 4)
          ]),
          C("div", {
            ref_key: "bottomRow",
            ref: o,
            class: "sd-titles sd-titles-bottom",
            style: ge({ marginLeft: `${We(At)}px` })
          }, [
            ($(!0), O(J, null, _e(w.model.columns, (I) => ($(), Ve(qn, {
              key: I.instanceId,
              column: I,
              edge: "bottom",
              onSelect: g
            }, null, 8, ["column"]))), 128))
          ], 4)
        ], 4)
      ], 512)
    ]));
  }
}), Va = {
  class: "adwsup",
  "aria-label": "Supervisor activity",
  "data-field": "supervisor"
}, Ka = { class: "adwsup-bar" }, Ga = { class: "adwdbg-note" }, qa = ["value"], Ja = ["value"], za = { class: "adwdbg-note" }, Ya = ["value"], Xa = ["value"], Za = ["aria-pressed"], Qa = ["data-supervisor-state"], ec = { class: "adwdbg-note" }, tc = {
  key: 0,
  class: "adwdbg-warn",
  "data-warning": "supervisor",
  role: "status"
}, sc = { class: "adwdbg-log" }, nc = {
  class: "adwdbg-log-lines adwsup-lines",
  role: "log",
  "aria-label": "Supervisor records"
}, rc = {
  key: 0,
  class: "adwsup-empty",
  "data-field": "supervisor-empty"
}, ic = ["data-kind", "data-state"], oc = { class: "adwsup-at" }, lc = { class: "adwsup-who" }, ac = { class: "adwsup-kind" }, cc = { class: "adwsup-text" }, uc = {
  key: 0,
  class: "adwsup-ids"
}, fc = /* @__PURE__ */ Fe({
  __name: "SupervisorPane",
  props: {
    supervisor: {}
  },
  emits: ["machine", "agent", "correlate"],
  setup(e, { emit: t }) {
    const s = t;
    function n(r, i) {
      const o = r.target.value;
      s(i === "machine" ? "machine" : "agent", o);
    }
    return (r, i) => ($(), O("section", Va, [
      C("div", Ka, [
        i[6] || (i[6] = C("strong", null, "Supervisors", -1)),
        C("label", Ga, [
          i[3] || (i[3] = ve("Machine ")),
          C("select", {
            "data-field": "supervisor-machine",
            value: r.supervisor.machine,
            onChange: i[0] || (i[0] = (o) => n(o, "machine"))
          }, [
            ($(!0), O(J, null, _e(r.supervisor.machines, (o) => ($(), O("option", {
              key: o,
              value: o
            }, M(o === "DAD" ? "Dad's computer" : o || "This machine"), 9, Ja))), 128))
          ], 40, qa)
        ]),
        C("label", za, [
          i[5] || (i[5] = ve("Agent ")),
          C("select", {
            "data-field": "supervisor-agent",
            value: r.supervisor.agent,
            onChange: i[1] || (i[1] = (o) => n(o, "agent"))
          }, [
            i[4] || (i[4] = C("option", { value: "" }, "All agents", -1)),
            ($(!0), O(J, null, _e(r.supervisor.agents, (o) => ($(), O("option", {
              key: o,
              value: o
            }, M(o), 9, Xa))), 128))
          ], 40, Ya)
        ]),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "supervisor-correlate",
          "aria-pressed": r.supervisor.correlate,
          onClick: i[2] || (i[2] = (o) => s("correlate"))
        }, M(r.supervisor.correlateLabel), 9, Za),
        r.supervisor.awake ? ($(), O("span", {
          key: 0,
          class: "adwdbg-chip",
          "data-field": "supervisor-state",
          "data-supervisor-state": r.supervisor.awake
        }, M(r.supervisor.awake), 9, Qa)) : te("", !0),
        C("span", ec, M(r.supervisor.lines.length) + " of " + M(r.supervisor.total) + " records", 1)
      ]),
      r.supervisor.error ? ($(), O("p", tc, " Supervisor records could not be read: " + M(r.supervisor.error) + ". This is a connection problem, not a supervisor failure. ", 1)) : te("", !0),
      ($(!0), O(J, null, _e(r.supervisor.gaps, (o) => ($(), O("p", {
        key: o,
        class: "adwdbg-note",
        "data-field": "supervisor-gap"
      }, "Not shown: " + M(o), 1))), 128)),
      C("div", sc, [
        C("div", nc, [
          r.supervisor.lines.length ? te("", !0) : ($(), O("p", rc, M(r.supervisor.total ? "No supervisor record matches this filter." : "No supervisor record has been read yet."), 1)),
          ($(!0), O(J, null, _e(r.supervisor.lines, (o) => ($(), O("div", {
            key: o.key,
            class: "adwsup-line",
            "data-kind": o.kind,
            "data-state": o.state
          }, [
            C("span", oc, M(o.at), 1),
            C("span", lc, M(o.machine) + "/" + M(o.agent), 1),
            C("span", ac, [
              ve(M(o.kind), 1),
              o.state ? ($(), O(J, { key: 0 }, [
                ve(" · " + M(o.state), 1)
              ], 64)) : te("", !0)
            ]),
            C("span", cc, M(o.text), 1),
            o.ids ? ($(), O("span", uc, M(o.ids), 1)) : te("", !0)
          ], 8, ic))), 128))
        ])
      ])
    ]));
  }
}), dc = {
  key: 0,
  class: "adwdbg",
  "aria-label": "Live ADW sequence debugger"
}, hc = { class: "adwdbg-head" }, pc = ["title"], gc = {
  "data-field": "adw",
  class: "adwdbg-note"
}, mc = {
  "data-field": "run",
  class: "adwdbg-note"
}, bc = ["data-run-status"], _c = ["data-mode"], vc = {
  class: "adwdbg-legend",
  "aria-label": "Status colours"
}, wc = ["data-status"], yc = {
  key: 0,
  class: "adwdbg-warn",
  "data-warning": "connection",
  role: "status"
}, Sc = {
  key: 1,
  class: "adwdbg-warn",
  "data-warning": "feed",
  role: "status"
}, xc = {
  key: 2,
  class: "adwdbg-warn",
  "data-warning": "render",
  role: "alert"
}, Ac = {
  key: 4,
  class: "adwdbg-idle",
  "data-field": "idle"
}, Ic = { class: "adwdbg-bar" }, Cc = ["aria-pressed"], $c = {
  key: 0,
  class: "adwdbg-note"
}, Ec = {
  key: 1,
  class: "adwdbg-note"
}, Tc = ["disabled"], Mc = ["disabled", "title"], Oc = {
  key: 2,
  class: "adwdbg-note"
}, Rc = {
  class: "adwdbg-note",
  "data-field": "timing"
}, Dc = /* @__PURE__ */ Fe({
  __name: "DebuggerPanel",
  props: {
    controller: {}
  },
  setup(e) {
    const t = e, s = Gi(null), n = t.controller.subscribe((i) => {
      s.value = i;
    });
    ln(n), Or((i) => (t.controller.reportRenderError(i instanceof Error ? i.message : String(i)), !1));
    const r = [
      ["waiting", "Waiting"],
      ["running", "Running"],
      ["stalled", "Stalled"],
      ["fail", "Fail"],
      ["pass", "Pass"]
    ];
    return (i, o) => s.value ? ($(), O("section", dc, [
      C("header", hc, [
        C("strong", {
          class: "adwdbg-title",
          "data-field": "headline",
          title: s.value.adwName || void 0,
          "aria-live": "polite"
        }, M(s.value.headline), 9, pc),
        s.value.runId ? ($(), O(J, { key: 0 }, [
          C("span", gc, M(s.value.adwName), 1),
          C("span", mc, "run " + M(s.value.runId), 1),
          C("span", {
            class: "adwdbg-chip",
            "data-run-status": s.value.runStatus,
            "data-field": "status"
          }, M(s.value.runStatus), 9, bc)
        ], 64)) : te("", !0),
        C("span", {
          class: "adwdbg-chip",
          "data-mode": s.value.mode,
          "data-field": "mode"
        }, M(s.value.modeLabel), 9, _c),
        C("span", vc, [
          ($(), O(J, null, _e(r, ([l, c]) => C("span", {
            key: l,
            class: "adwdbg-key",
            "data-status": l
          }, M(c), 9, wc)), 64)),
          o[9] || (o[9] = C("span", { class: "adwdbg-key adwdbg-key-selected" }, "Selected", -1))
        ])
      ]),
      s.value.connection.status === "disconnected" ? ($(), O("p", yc, " Event feed disconnected (attempt " + M(s.value.connection.attempts) + "): " + M(s.value.connection.reason) + ". The diagram shows the last events received; this is a connection problem, not an ADW failure. ", 1)) : s.value.connection.status === "degraded" ? ($(), O("p", Sc, " The dashboard cannot read the ADW trace: " + M(s.value.connection.reason), 1)) : te("", !0),
      s.value.renderError ? ($(), O("p", xc, " Diagram could not be redrawn (" + M(s.value.renderError) + "). Showing the last good diagram; the terminal is unaffected. ", 1)) : te("", !0),
      s.value.diagram.columns.length ? ($(), Ve(Ua, {
        key: 3,
        model: s.value.diagram,
        onPhaseClick: o[0] || (o[0] = (l) => t.controller.selectPhase(l)),
        onRunnerClick: o[1] || (o[1] = (l) => t.controller.allEvents())
      }, null, 8, ["model"])) : ($(), O("p", Ac, M(s.value.runId ? "This run has not started a step yet." : "No ADW run has been recorded yet."), 1)),
      C("div", Ic, [
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "follow-live",
          onClick: o[2] || (o[2] = (l) => t.controller.followLive())
        }, "Follow live"),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "dads-computer-only",
          "aria-pressed": s.value.dadsComputerOnly,
          onClick: o[3] || (o[3] = (l) => t.controller.toggleDadsComputerOnly())
        }, " Dad's Computer Only ", 8, Cc),
        s.value.dadsComputerOnly && !s.value.dadsComputerFilterAvailable ? ($(), O("span", $c, " Execution host metadata is not available; no runs can be verified as Dad's computer. ")) : s.value.dadsComputerOnly && s.value.dadsComputerVisibleRuns === 0 ? ($(), O("span", Ec, " No verified Dad's computer runs. ")) : te("", !0),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "all-events",
          disabled: !s.value.phaseSelected,
          onClick: o[4] || (o[4] = (l) => t.controller.allEvents())
        }, "All events", 8, Tc),
        C("button", {
          type: "button",
          class: "am-btn",
          "data-action": "clear-run",
          disabled: !!s.value.clearDisabledReason,
          title: s.value.clearDisabledReason,
          onClick: o[5] || (o[5] = (l) => t.controller.clearSelectedRun())
        }, M(s.value.clearLabel), 9, Mc),
        s.value.clearDisabledReason ? ($(), O("span", Oc, M(s.value.clearDisabledReason), 1)) : te("", !0),
        C("span", Rc, [
          ve(" stall timeout " + M(s.value.stallTimeoutSeconds) + "s", 1),
          s.value.lastDelayMs !== null ? ($(), O(J, { key: 0 }, [
            ve(" · last event shown " + M(s.value.lastDelayMs) + " ms after it was recorded", 1)
          ], 64)) : te("", !0)
        ])
      ]),
      ye(ya, {
        lines: s.value.lines,
        label: `ADW events — ${s.value.filterLabel}`,
        "failure-detail": s.value.failureDetail,
        tall: s.value.phaseSelected
      }, null, 8, ["lines", "label", "failure-detail", "tall"]),
      s.value.supervisor.available ? ($(), Ve(fc, {
        key: 5,
        supervisor: s.value.supervisor,
        onMachine: o[6] || (o[6] = (l) => t.controller.selectSupervisorMachine(l)),
        onAgent: o[7] || (o[7] = (l) => t.controller.selectSupervisorAgent(l)),
        onCorrelate: o[8] || (o[8] = (l) => t.controller.toggleSupervisorCorrelation())
      }, null, 8, ["supervisor"])) : te("", !0)
    ])) : te("", !0);
  }
});
function Pc(e = document) {
  const t = e.getElementById("terminal"), s = e.getElementById("terminal-stream"), n = (t == null ? void 0 : t.querySelector(".terminal-toolbar")) ?? s;
  if (!t || !s || !n || e.getElementById("adw-debugger-root"))
    return null;
  const r = e.createElement("div");
  r.id = "adw-debugger-root", n.parentNode.insertBefore(r, n);
  const i = new aa(), o = new ra({
    source: new da(new Gn(), i, {
      url: "/api/adw-debugger/feed",
      activeMs: 500,
      idleMs: 5e3,
      retryStepMs: 1e3,
      retryMaxMs: 5e3,
      isActive: () => t.classList.contains("active") && e.visibilityState !== "hidden"
    }),
    selection: new oa(),
    stall: new la(),
    renderer: new ha(),
    cleared: new ua(),
    legacy: new fa(s),
    clock: new ca(),
    timer: i,
    supervisor: new pa(new Gn(), i, {
      url: "/api/live-activity",
      activeMs: 3e3,
      idleMs: 15e3,
      retryStepMs: 2e3,
      retryMaxMs: 15e3,
      isActive: () => t.classList.contains("active") && e.visibilityState !== "hidden"
    }),
    machines: ["", "SQMC", "BATI", "R46", "DAD"]
  }), l = Cl(Dc, { controller: o });
  l.mount(r), o.start();
  const c = () => o.wake(), f = new MutationObserver(c);
  return f.observe(t, { attributes: !0, attributeFilter: ["class"] }), e.addEventListener("visibilitychange", c), {
    controller: o,
    unmount() {
      f.disconnect(), e.removeEventListener("visibilitychange", c), o.dispose(), l.unmount(), r.remove();
    }
  };
}
window.adwDebugger = Pc();
export {
  Pc as mountAdwDebugger
};
