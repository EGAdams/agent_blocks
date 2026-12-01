var ui = Object.defineProperty;
var fi = (e, t, s) => t in e ? ui(e, t, { enumerable: !0, configurable: !0, writable: !0, value: s }) : e[t] = s;
var W = (e, t, s) => fi(e, typeof t != "symbol" ? t + "" : t, s);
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
const G = {}, ut = [], Te = () => {
}, di = () => !1, os = (e) => e.charCodeAt(0) === 111 && e.charCodeAt(1) === 110 && // uppercase letter
(e.charCodeAt(2) > 122 || e.charCodeAt(2) < 97), qs = (e) => e.startsWith("onUpdate:"), re = Object.assign, Js = (e, t) => {
  const s = e.indexOf(t);
  s > -1 && e.splice(s, 1);
}, hi = Object.prototype.hasOwnProperty, N = (e, t) => hi.call(e, t), R = Array.isArray, ft = (e) => ls(e) === "[object Map]", Jn = (e) => ls(e) === "[object Set]", M = (e) => typeof e == "function", Z = (e) => typeof e == "string", Ue = (e) => typeof e == "symbol", z = (e) => e !== null && typeof e == "object", zn = (e) => (z(e) || M(e)) && M(e.then) && M(e.catch), Yn = Object.prototype.toString, ls = (e) => Yn.call(e), pi = (e) => ls(e).slice(8, -1), Xn = (e) => ls(e) === "[object Object]", zs = (e) => Z(e) && e !== "NaN" && e[0] !== "-" && "" + parseInt(e, 10) === e, It = /* @__PURE__ */ Gs(
  // the leading comma is intentional so empty string "" is also included
  ",key,ref,ref_for,ref_key,onVnodeBeforeMount,onVnodeMounted,onVnodeBeforeUpdate,onVnodeUpdated,onVnodeBeforeUnmount,onVnodeUnmounted"
), cs = (e) => {
  const t = /* @__PURE__ */ Object.create(null);
  return (s) => t[s] || (t[s] = e(s));
}, gi = /-(\w)/g, We = cs(
  (e) => e.replace(gi, (t, s) => s ? s.toUpperCase() : "")
), mi = /\B([A-Z])/g, ot = cs(
  (e) => e.replace(mi, "-$1").toLowerCase()
), Zn = cs((e) => e.charAt(0).toUpperCase() + e.slice(1)), bs = cs(
  (e) => e ? `on${Zn(e)}` : ""
), Be = (e, t) => !Object.is(e, t), ws = (e, ...t) => {
  for (let s = 0; s < e.length; s++)
    e[s](...t);
}, Qn = (e, t, s, n = !1) => {
  Object.defineProperty(e, t, {
    configurable: !0,
    enumerable: !1,
    writable: n,
    value: s
  });
}, _i = (e) => {
  const t = parseFloat(e);
  return isNaN(t) ? e : t;
};
let _n;
const as = () => _n || (_n = typeof globalThis < "u" ? globalThis : typeof self < "u" ? self : typeof window < "u" ? window : typeof global < "u" ? global : {});
function pe(e) {
  if (R(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++) {
      const n = e[s], r = Z(n) ? yi(n) : pe(n);
      if (r)
        for (const i in r)
          t[i] = r[i];
    }
    return t;
  } else if (Z(e) || z(e))
    return e;
}
const bi = /;(?![^(]*\))/g, wi = /:([^]+)/, vi = /\/\*[^]*?\*\//g;
function yi(e) {
  const t = {};
  return e.replace(vi, "").split(bi).forEach((s) => {
    if (s) {
      const n = s.split(wi);
      n.length > 1 && (t[n[0].trim()] = n[1].trim());
    }
  }), t;
}
function Ve(e) {
  let t = "";
  if (Z(e))
    t = e;
  else if (R(e))
    for (let s = 0; s < e.length; s++) {
      const n = Ve(e[s]);
      n && (t += n + " ");
    }
  else if (z(e))
    for (const s in e)
      e[s] && (t += s + " ");
  return t.trim();
}
const xi = "itemscope,allowfullscreen,formnovalidate,ismap,nomodule,novalidate,readonly", Si = /* @__PURE__ */ Gs(xi);
function er(e) {
  return !!e || e === "";
}
const tr = (e) => !!(e && e.__v_isRef === !0), J = (e) => Z(e) ? e : e == null ? "" : R(e) || z(e) && (e.toString === Yn || !M(e.toString)) ? tr(e) ? J(e.value) : JSON.stringify(e, sr, 2) : String(e), sr = (e, t) => tr(t) ? sr(e, t.value) : ft(t) ? {
  [`Map(${t.size})`]: [...t.entries()].reduce(
    (s, [n, r], i) => (s[vs(n, i) + " =>"] = r, s),
    {}
  )
} : Jn(t) ? {
  [`Set(${t.size})`]: [...t.values()].map((s) => vs(s))
} : Ue(t) ? vs(t) : z(t) && !R(t) && !Xn(t) ? String(t) : t, vs = (e, t = "") => {
  var s;
  return (
    // Symbol.description in es2019+ so we need to cast here to pass
    // the lib: es2016 check
    Ue(e) ? `Symbol(${(s = e.description) != null ? s : t})` : e
  );
};
/**
* @vue/reactivity v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let he;
class Ai {
  constructor(t = !1) {
    this.detached = t, this._active = !0, this.effects = [], this.cleanups = [], this._isPaused = !1, this.parent = he, !t && he && (this.index = (he.scopes || (he.scopes = [])).push(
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
      const s = he;
      try {
        return he = this, t();
      } finally {
        he = s;
      }
    }
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  on() {
    he = this;
  }
  /**
   * This should only be called on non-detached scopes
   * @internal
   */
  off() {
    he = this.parent;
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
  return he;
}
let K;
const ys = /* @__PURE__ */ new WeakSet();
class nr {
  constructor(t) {
    this.fn = t, this.deps = void 0, this.depsTail = void 0, this.flags = 5, this.next = void 0, this.cleanup = void 0, this.scheduler = void 0, he && he.active && he.effects.push(this);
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
    this.flags |= 2, bn(this), or(this);
    const t = K, s = _e;
    K = this, _e = !0;
    try {
      return this.fn();
    } finally {
      lr(this), K = t, _e = s, this.flags &= -3;
    }
  }
  stop() {
    if (this.flags & 1) {
      for (let t = this.deps; t; t = t.nextDep)
        Zs(t);
      this.deps = this.depsTail = void 0, bn(this), this.onStop && this.onStop(), this.flags &= -2;
    }
  }
  trigger() {
    this.flags & 64 ? ys.add(this) : this.scheduler ? this.scheduler() : this.runIfDirty();
  }
  /**
   * @internal
   */
  runIfDirty() {
    Ms(this) && this.run();
  }
  get dirty() {
    return Ms(this);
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
function Ms(e) {
  for (let t = e.deps; t; t = t.nextDep)
    if (t.dep.version !== t.version || t.dep.computed && (cr(t.dep.computed) || t.dep.version !== t.version))
      return !0;
  return !!e._dirty;
}
function cr(e) {
  if (e.flags & 4 && !(e.flags & 16) || (e.flags &= -17, e.globalVersion === Rt))
    return;
  e.globalVersion = Rt;
  const t = e.dep;
  if (e.flags |= 2, t.version > 0 && !e.isSSR && e.deps && !Ms(e)) {
    e.flags &= -3;
    return;
  }
  const s = K, n = _e;
  K = e, _e = !0;
  try {
    or(e);
    const r = e.fn(e._value);
    (t.version === 0 || Be(r, e._value)) && (e._value = r, t.version++);
  } catch (r) {
    throw t.version++, r;
  } finally {
    K = s, _e = n, lr(e), e.flags &= -3;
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
let _e = !0;
const ar = [];
function Ke() {
  ar.push(_e), _e = !1;
}
function Ge() {
  const e = ar.pop();
  _e = e === void 0 ? !0 : e;
}
function bn(e) {
  const { cleanup: t } = e;
  if (e.cleanup = void 0, t) {
    const s = K;
    K = void 0;
    try {
      t();
    } finally {
      K = s;
    }
  }
}
let Rt = 0;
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
    if (!K || !_e || K === this.computed)
      return;
    let s = this.activeLink;
    if (s === void 0 || s.sub !== K)
      s = this.activeLink = new $i(K, this), K.deps ? (s.prevDep = K.depsTail, K.depsTail.nextDep = s, K.depsTail = s) : K.deps = K.depsTail = s, ur(s);
    else if (s.version === -1 && (s.version = this.version, s.nextDep)) {
      const n = s.nextDep;
      n.prevDep = s.prevDep, s.prevDep && (s.prevDep.nextDep = n), s.prevDep = K.depsTail, s.nextDep = void 0, K.depsTail.nextDep = s, K.depsTail = s, K.deps === s && (K.deps = n);
    }
    return s;
  }
  trigger(t) {
    this.version++, Rt++, this.notify(t);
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
const Ps = /* @__PURE__ */ new WeakMap(), st = Symbol(
  ""
), Ds = Symbol(
  ""
), Mt = Symbol(
  ""
);
function te(e, t, s) {
  if (_e && K) {
    let n = Ps.get(e);
    n || Ps.set(e, n = /* @__PURE__ */ new Map());
    let r = n.get(s);
    r || (n.set(s, r = new Qs()), r.map = n, r.key = s), r.track();
  }
}
function Pe(e, t, s, n, r, i) {
  const o = Ps.get(e);
  if (!o) {
    Rt++;
    return;
  }
  const l = (a) => {
    a && a.trigger();
  };
  if (Ys(), t === "clear")
    o.forEach(l);
  else {
    const a = R(e), f = a && zs(s);
    if (a && s === "length") {
      const d = Number(n);
      o.forEach((p, g) => {
        (g === "length" || g === Mt || !Ue(g) && g >= d) && l(p);
      });
    } else
      switch ((s !== void 0 || o.has(void 0)) && l(o.get(s)), f && l(o.get(Mt)), t) {
        case "add":
          a ? f && l(o.get("length")) : (l(o.get(st)), ft(e) && l(o.get(Ds)));
          break;
        case "delete":
          a || (l(o.get(st)), ft(e) && l(o.get(Ds)));
          break;
        case "set":
          ft(e) && l(o.get(st));
          break;
      }
  }
  Xs();
}
function lt(e) {
  const t = k(e);
  return t === e ? t : (te(t, "iterate", Mt), me(e) ? t : t.map(se));
}
function us(e) {
  return te(e = k(e), "iterate", Mt), e;
}
const Ei = {
  __proto__: null,
  [Symbol.iterator]() {
    return xs(this, Symbol.iterator, se);
  },
  concat(...e) {
    return lt(this).concat(
      ...e.map((t) => R(t) ? lt(t) : t)
    );
  },
  entries() {
    return xs(this, "entries", (e) => (e[1] = se(e[1]), e));
  },
  every(e, t) {
    return Re(this, "every", e, t, void 0, arguments);
  },
  filter(e, t) {
    return Re(this, "filter", e, t, (s) => s.map(se), arguments);
  },
  find(e, t) {
    return Re(this, "find", e, t, se, arguments);
  },
  findIndex(e, t) {
    return Re(this, "findIndex", e, t, void 0, arguments);
  },
  findLast(e, t) {
    return Re(this, "findLast", e, t, se, arguments);
  },
  findLastIndex(e, t) {
    return Re(this, "findLastIndex", e, t, void 0, arguments);
  },
  // flat, flatMap could benefit from ARRAY_ITERATE but are not straight-forward to implement
  forEach(e, t) {
    return Re(this, "forEach", e, t, void 0, arguments);
  },
  includes(...e) {
    return Ss(this, "includes", e);
  },
  indexOf(...e) {
    return Ss(this, "indexOf", e);
  },
  join(e) {
    return lt(this).join(e);
  },
  // keys() iterator only reads `length`, no optimisation required
  lastIndexOf(...e) {
    return Ss(this, "lastIndexOf", e);
  },
  map(e, t) {
    return Re(this, "map", e, t, void 0, arguments);
  },
  pop() {
    return vt(this, "pop");
  },
  push(...e) {
    return vt(this, "push", e);
  },
  reduce(e, ...t) {
    return wn(this, "reduce", e, t);
  },
  reduceRight(e, ...t) {
    return wn(this, "reduceRight", e, t);
  },
  shift() {
    return vt(this, "shift");
  },
  // slice could use ARRAY_ITERATE but also seems to beg for range tracking
  some(e, t) {
    return Re(this, "some", e, t, void 0, arguments);
  },
  splice(...e) {
    return vt(this, "splice", e);
  },
  toReversed() {
    return lt(this).toReversed();
  },
  toSorted(e) {
    return lt(this).toSorted(e);
  },
  toSpliced(...e) {
    return lt(this).toSpliced(...e);
  },
  unshift(...e) {
    return vt(this, "unshift", e);
  },
  values() {
    return xs(this, "values", se);
  }
};
function xs(e, t, s) {
  const n = us(e), r = n[t]();
  return n !== e && !me(e) && (r._next = r.next, r.next = () => {
    const i = r._next();
    return i.value && (i.value = s(i.value)), i;
  }), r;
}
const Ti = Array.prototype;
function Re(e, t, s, n, r, i) {
  const o = us(e), l = o !== e && !me(e), a = o[t];
  if (a !== Ti[t]) {
    const p = a.apply(e, i);
    return l ? se(p) : p;
  }
  let f = s;
  o !== e && (l ? f = function(p, g) {
    return s.call(this, se(p), g, e);
  } : s.length > 2 && (f = function(p, g) {
    return s.call(this, p, g, e);
  }));
  const d = a.call(o, f, n);
  return l && r ? r(d) : d;
}
function wn(e, t, s, n) {
  const r = us(e);
  let i = s;
  return r !== e && (me(e) ? s.length > 3 && (i = function(o, l, a) {
    return s.call(this, o, l, a, e);
  }) : i = function(o, l, a) {
    return s.call(this, o, se(l), a, e);
  }), r[t](i, ...n);
}
function Ss(e, t, s) {
  const n = k(e);
  te(n, "iterate", Mt);
  const r = n[t](...s);
  return (r === -1 || r === !1) && nn(s[0]) ? (s[0] = k(s[0]), n[t](...s)) : r;
}
function vt(e, t, s = []) {
  Ke(), Ys();
  const n = k(e)[t].apply(e, s);
  return Xs(), Ge(), n;
}
const Oi = /* @__PURE__ */ Gs("__proto__,__v_isRef,__isVue"), fr = new Set(
  /* @__PURE__ */ Object.getOwnPropertyNames(Symbol).filter((e) => e !== "arguments" && e !== "caller").map((e) => Symbol[e]).filter(Ue)
);
function Ri(e) {
  Ue(e) || (e = String(e));
  const t = k(this);
  return te(t, "has", e), t.hasOwnProperty(e);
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
    const o = R(t);
    if (!r) {
      let a;
      if (o && (a = Ei[s]))
        return a;
      if (s === "hasOwnProperty")
        return Ri;
    }
    const l = Reflect.get(
      t,
      s,
      // if this is a proxy wrapping a ref, return methods using the raw ref
      // as receiver so that we don't have to call `toRaw` on the ref in all
      // its class methods
      ne(t) ? t : n
    );
    return (Ue(s) ? fr.has(s) : Oi(s)) || (r || te(t, "get", s), i) ? l : ne(l) ? o && zs(s) ? l : l.value : z(l) ? r ? _r(l) : tn(l) : l;
  }
}
class hr extends dr {
  constructor(t = !1) {
    super(!1, t);
  }
  set(t, s, n, r) {
    let i = t[s];
    if (!this._isShallow) {
      const a = rt(i);
      if (!me(n) && !rt(n) && (i = k(i), n = k(n)), !R(t) && ne(i) && !ne(n))
        return a ? !1 : (i.value = n, !0);
    }
    const o = R(t) && zs(s) ? Number(s) < t.length : N(t, s), l = Reflect.set(
      t,
      s,
      n,
      ne(t) ? t : r
    );
    return t === k(r) && (o ? Be(n, i) && Pe(t, "set", s, n) : Pe(t, "add", s, n)), l;
  }
  deleteProperty(t, s) {
    const n = N(t, s);
    t[s];
    const r = Reflect.deleteProperty(t, s);
    return r && n && Pe(t, "delete", s, void 0), r;
  }
  has(t, s) {
    const n = Reflect.has(t, s);
    return (!Ue(s) || !fr.has(s)) && te(t, "has", s), n;
  }
  ownKeys(t) {
    return te(
      t,
      "iterate",
      R(t) ? "length" : st
    ), Reflect.ownKeys(t);
  }
}
class Mi extends dr {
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
const Pi = /* @__PURE__ */ new hr(), Di = /* @__PURE__ */ new Mi(), Fi = /* @__PURE__ */ new hr(!0);
const Fs = (e) => e, Vt = (e) => Reflect.getPrototypeOf(e);
function ki(e, t, s) {
  return function(...n) {
    const r = this.__v_raw, i = k(r), o = ft(i), l = e === "entries" || e === Symbol.iterator && o, a = e === "keys" && o, f = r[e](...n), d = s ? Fs : t ? ks : se;
    return !t && te(
      i,
      "iterate",
      a ? Ds : st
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
      const i = this.__v_raw, o = k(i), l = k(r);
      e || (Be(r, l) && te(o, "get", r), te(o, "get", l));
      const { has: a } = Vt(o), f = t ? Fs : e ? ks : se;
      if (a.call(o, r))
        return f(i.get(r));
      if (a.call(o, l))
        return f(i.get(l));
      i !== o && i.get(r);
    },
    get size() {
      const r = this.__v_raw;
      return !e && te(k(r), "iterate", st), Reflect.get(r, "size", r);
    },
    has(r) {
      const i = this.__v_raw, o = k(i), l = k(r);
      return e || (Be(r, l) && te(o, "has", r), te(o, "has", l)), r === l ? i.has(r) : i.has(r) || i.has(l);
    },
    forEach(r, i) {
      const o = this, l = o.__v_raw, a = k(l), f = t ? Fs : e ? ks : se;
      return !e && te(a, "iterate", st), l.forEach((d, p) => r.call(i, f(d), f(p), o));
    }
  };
  return re(
    s,
    e ? {
      add: Kt("add"),
      set: Kt("set"),
      delete: Kt("delete"),
      clear: Kt("clear")
    } : {
      add(r) {
        !t && !me(r) && !rt(r) && (r = k(r));
        const i = k(this);
        return Vt(i).has.call(i, r) || (i.add(r), Pe(i, "add", r, r)), this;
      },
      set(r, i) {
        !t && !me(i) && !rt(i) && (i = k(i));
        const o = k(this), { has: l, get: a } = Vt(o);
        let f = l.call(o, r);
        f || (r = k(r), f = l.call(o, r));
        const d = a.call(o, r);
        return o.set(r, i), f ? Be(i, d) && Pe(o, "set", r, i) : Pe(o, "add", r, i), this;
      },
      delete(r) {
        const i = k(this), { has: o, get: l } = Vt(i);
        let a = o.call(i, r);
        a || (r = k(r), a = o.call(i, r)), l && l.call(i, r);
        const f = i.delete(r);
        return a && Pe(i, "delete", r, void 0), f;
      },
      clear() {
        const r = k(this), i = r.size !== 0, o = r.clear();
        return i && Pe(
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
    s[r] = ki(r, e, t);
  }), s;
}
function en(e, t) {
  const s = Ni(e, t);
  return (n, r, i) => r === "__v_isReactive" ? !e : r === "__v_isReadonly" ? e : r === "__v_raw" ? n : Reflect.get(
    N(s, r) && r in n ? s : n,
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
  return rt(e) ? e : sn(
    e,
    !1,
    Pi,
    Li,
    pr
  );
}
function Vi(e) {
  return sn(
    e,
    !1,
    Fi,
    Hi,
    gr
  );
}
function _r(e) {
  return sn(
    e,
    !0,
    Di,
    ji,
    mr
  );
}
function sn(e, t, s, n, r) {
  if (!z(e) || e.__v_raw && !(t && e.__v_isReactive))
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
function dt(e) {
  return rt(e) ? dt(e.__v_raw) : !!(e && e.__v_isReactive);
}
function rt(e) {
  return !!(e && e.__v_isReadonly);
}
function me(e) {
  return !!(e && e.__v_isShallow);
}
function nn(e) {
  return e ? !!e.__v_raw : !1;
}
function k(e) {
  const t = e && e.__v_raw;
  return t ? k(t) : e;
}
function Ki(e) {
  return !N(e, "__v_skip") && Object.isExtensible(e) && Qn(e, "__v_skip", !0), e;
}
const se = (e) => z(e) ? tn(e) : e, ks = (e) => z(e) ? _r(e) : e;
function ne(e) {
  return e ? e.__v_isRef === !0 : !1;
}
function et(e) {
  return br(e, !1);
}
function Gi(e) {
  return br(e, !0);
}
function br(e, t) {
  return ne(e) ? e : new qi(e, t);
}
class qi {
  constructor(t, s) {
    this.dep = new Qs(), this.__v_isRef = !0, this.__v_isShallow = !1, this._rawValue = s ? t : k(t), this._value = s ? t : se(t), this.__v_isShallow = s;
  }
  get value() {
    return this.dep.track(), this._value;
  }
  set value(t) {
    const s = this._rawValue, n = this.__v_isShallow || me(t) || rt(t);
    t = n ? t : k(t), Be(t, s) && (this._rawValue = t, this._value = n ? t : se(t), this.dep.trigger());
  }
}
function He(e) {
  return ne(e) ? e.value : e;
}
const Ji = {
  get: (e, t, s) => t === "__v_raw" ? e : He(Reflect.get(e, t, s)),
  set: (e, t, s, n) => {
    const r = e[t];
    return ne(r) && !ne(s) ? (r.value = s, !0) : Reflect.set(e, t, s, n);
  }
};
function wr(e) {
  return dt(e) ? e : new Proxy(e, Ji);
}
class zi {
  constructor(t, s, n) {
    this.fn = t, this.setter = s, this._value = void 0, this.dep = new Qs(this), this.__v_isRef = !0, this.deps = void 0, this.depsTail = void 0, this.flags = 16, this.globalVersion = Rt - 1, this.next = void 0, this.effect = this, this.__v_isReadonly = !s, this.isSSR = n;
  }
  /**
   * @internal
   */
  notify() {
    if (this.flags |= 16, !(this.flags & 8) && // avoid infinite self recursion
    K !== this)
      return ir(this, !0), !0;
  }
  get value() {
    const t = this.dep.track();
    return cr(this), t && (t.version = this.dep.version), this._value;
  }
  set value(t) {
    this.setter && this.setter(t);
  }
}
function Yi(e, t, s = !1) {
  let n, r;
  return M(e) ? n = e : (n = e.get, r = e.set), new zi(n, r, s);
}
const Gt = {}, Zt = /* @__PURE__ */ new WeakMap();
let Qe;
function Xi(e, t = !1, s = Qe) {
  if (s) {
    let n = Zt.get(s);
    n || Zt.set(s, n = []), n.push(e);
  }
}
function Zi(e, t, s = G) {
  const { immediate: n, deep: r, once: i, scheduler: o, augmentJob: l, call: a } = s, f = (T) => r ? T : me(T) || r === !1 || r === 0 ? je(T, 1) : je(T);
  let d, p, g, v, E = !1, I = !1;
  if (ne(e) ? (p = () => e.value, E = me(e)) : dt(e) ? (p = () => f(e), E = !0) : R(e) ? (I = !0, E = e.some((T) => dt(T) || me(T)), p = () => e.map((T) => {
    if (ne(T))
      return T.value;
    if (dt(T))
      return f(T);
    if (M(T))
      return a ? a(T, 2) : T();
  })) : M(e) ? t ? p = a ? () => a(e, 2) : e : p = () => {
    if (g) {
      Ke();
      try {
        g();
      } finally {
        Ge();
      }
    }
    const T = Qe;
    Qe = d;
    try {
      return a ? a(e, 3, [v]) : e(v);
    } finally {
      Qe = T;
    }
  } : p = Te, t && r) {
    const T = p, Q = r === !0 ? 1 / 0 : r;
    p = () => je(T(), Q);
  }
  const B = Ii(), D = () => {
    d.stop(), B && B.active && Js(B.effects, d);
  };
  if (i && t) {
    const T = t;
    t = (...Q) => {
      T(...Q), D();
    };
  }
  let Y = I ? new Array(e.length).fill(Gt) : Gt;
  const X = (T) => {
    if (!(!(d.flags & 1) || !d.dirty && !T))
      if (t) {
        const Q = d.run();
        if (r || E || (I ? Q.some((Fe, we) => Be(Fe, Y[we])) : Be(Q, Y))) {
          g && g();
          const Fe = Qe;
          Qe = d;
          try {
            const we = [
              Q,
              // pass undefined as the old value when it's changed for the first time
              Y === Gt ? void 0 : I && Y[0] === Gt ? [] : Y,
              v
            ];
            a ? a(t, 3, we) : (
              // @ts-expect-error
              t(...we)
            ), Y = Q;
          } finally {
            Qe = Fe;
          }
        }
      } else
        d.run();
  };
  return l && l(X), d = new nr(p), d.scheduler = o ? () => o(X, !1) : X, v = (T) => Xi(T, !1, d), g = d.onStop = () => {
    const T = Zt.get(d);
    if (T) {
      if (a)
        a(T, 4);
      else
        for (const Q of T) Q();
      Zt.delete(d);
    }
  }, t ? n ? X(!0) : Y = d.run() : o ? o(X.bind(null, !0), !0) : d.run(), D.pause = d.pause.bind(d), D.resume = d.resume.bind(d), D.stop = D, D;
}
function je(e, t = 1 / 0, s) {
  if (t <= 0 || !z(e) || e.__v_skip || (s = s || /* @__PURE__ */ new Set(), s.has(e)))
    return e;
  if (s.add(e), t--, ne(e))
    je(e.value, t, s);
  else if (R(e))
    for (let n = 0; n < e.length; n++)
      je(e[n], t, s);
  else if (Jn(e) || ft(e))
    e.forEach((n) => {
      je(n, t, s);
    });
  else if (Xn(e)) {
    for (const n in e)
      je(e[n], t, s);
    for (const n of Object.getOwnPropertySymbols(e))
      Object.prototype.propertyIsEnumerable.call(e, n) && je(e[n], t, s);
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
function Oe(e, t, s, n) {
  if (M(e)) {
    const r = Nt(e, t, s, n);
    return r && zn(r) && r.catch((i) => {
      fs(i, t, s);
    }), r;
  }
  if (R(e)) {
    const r = [];
    for (let i = 0; i < e.length; i++)
      r.push(Oe(e[i], t, s, n));
    return r;
  }
}
function fs(e, t, s, n = !0) {
  const r = t ? t.vnode : null, { errorHandler: i, throwUnhandledErrorInProduction: o } = t && t.appContext.config || G;
  if (t) {
    let l = t.parent;
    const a = t.proxy, f = `https://vuejs.org/error-reference/#runtime-${s}`;
    for (; l; ) {
      const d = l.ec;
      if (d) {
        for (let p = 0; p < d.length; p++)
          if (d[p](e, a, f) === !1)
            return;
      }
      l = l.parent;
    }
    if (i) {
      Ke(), Nt(i, null, 10, [
        e,
        a,
        f
      ]), Ge();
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
const le = [];
let Ie = -1;
const ht = [];
let Ne = null, ct = 0;
const vr = /* @__PURE__ */ Promise.resolve();
let Qt = null;
function yr(e) {
  const t = Qt || vr;
  return e ? t.then(this ? e.bind(this) : e) : t;
}
function eo(e) {
  let t = Ie + 1, s = le.length;
  for (; t < s; ) {
    const n = t + s >>> 1, r = le[n], i = Pt(r);
    i < e || i === e && r.flags & 2 ? t = n + 1 : s = n;
  }
  return t;
}
function rn(e) {
  if (!(e.flags & 1)) {
    const t = Pt(e), s = le[le.length - 1];
    !s || // fast path when the job id is larger than the tail
    !(e.flags & 2) && t >= Pt(s) ? le.push(e) : le.splice(eo(t), 0, e), e.flags |= 1, xr();
  }
}
function xr() {
  Qt || (Qt = vr.then(Ar));
}
function to(e) {
  R(e) ? ht.push(...e) : Ne && e.id === -1 ? Ne.splice(ct + 1, 0, e) : e.flags & 1 || (ht.push(e), e.flags |= 1), xr();
}
function vn(e, t, s = Ie + 1) {
  for (; s < le.length; s++) {
    const n = le[s];
    if (n && n.flags & 2) {
      if (e && n.id !== e.uid)
        continue;
      le.splice(s, 1), s--, n.flags & 4 && (n.flags &= -2), n(), n.flags & 4 || (n.flags &= -2);
    }
  }
}
function Sr(e) {
  if (ht.length) {
    const t = [...new Set(ht)].sort(
      (s, n) => Pt(s) - Pt(n)
    );
    if (ht.length = 0, Ne) {
      Ne.push(...t);
      return;
    }
    for (Ne = t, ct = 0; ct < Ne.length; ct++) {
      const s = Ne[ct];
      s.flags & 4 && (s.flags &= -2), s.flags & 8 || s(), s.flags &= -2;
    }
    Ne = null, ct = 0;
  }
}
const Pt = (e) => e.id == null ? e.flags & 2 ? -1 : 1 / 0 : e.id;
function Ar(e) {
  try {
    for (Ie = 0; Ie < le.length; Ie++) {
      const t = le[Ie];
      t && !(t.flags & 8) && (t.flags & 4 && (t.flags &= -2), Nt(
        t,
        t.i,
        t.i ? 15 : 14
      ), t.flags & 4 || (t.flags &= -2));
    }
  } finally {
    for (; Ie < le.length; Ie++) {
      const t = le[Ie];
      t && (t.flags &= -2);
    }
    Ie = -1, le.length = 0, Sr(), Qt = null, (le.length || ht.length) && Ar();
  }
}
let Ee = null, Ir = null;
function es(e) {
  const t = Ee;
  return Ee = e, Ir = e && e.type.__scopeId || null, t;
}
function so(e, t = Ee, s) {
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
function Xe(e, t, s, n) {
  const r = e.dirs, i = t && t.dirs;
  for (let o = 0; o < r.length; o++) {
    const l = r[o];
    i && (l.oldValue = i[o].value);
    let a = l.dir[n];
    a && (Ke(), Oe(a, s, 8, [
      e.el,
      l,
      e,
      t
    ]), Ge());
  }
}
const no = Symbol("_vte"), ro = (e) => e.__isTeleport;
function on(e, t) {
  e.shapeFlag & 6 && e.component ? (e.transition = t, on(e.component.subTree, t)) : e.shapeFlag & 128 ? (e.ssContent.transition = t.clone(e.ssContent), e.ssFallback.transition = t.clone(e.ssFallback)) : e.transition = t;
}
/*! #__NO_SIDE_EFFECTS__ */
// @__NO_SIDE_EFFECTS__
function qe(e, t) {
  return M(e) ? (
    // #8236: extend call and options.name access are considered side-effects
    // by Rollup, so we have to wrap it in a pure-annotated IIFE.
    re({ name: e.name }, t, { setup: e })
  ) : e;
}
function Cr(e) {
  e.ids = [e.ids[0] + e.ids[2]++ + "-", 0, 0];
}
function ts(e, t, s, n, r = !1) {
  if (R(e)) {
    e.forEach(
      (E, I) => ts(
        E,
        t && (R(t) ? t[I] : t),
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
  const i = n.shapeFlag & 4 ? un(n.component) : n.el, o = r ? null : i, { i: l, r: a } = e, f = t && t.r, d = l.refs === G ? l.refs = {} : l.refs, p = l.setupState, g = k(p), v = p === G ? () => !1 : (E) => N(g, E);
  if (f != null && f !== a && (Z(f) ? (d[f] = null, v(f) && (p[f] = null)) : ne(f) && (f.value = null)), M(a))
    Nt(a, l, 12, [o, d]);
  else {
    const E = Z(a), I = ne(a);
    if (E || I) {
      const B = () => {
        if (e.f) {
          const D = E ? v(a) ? p[a] : d[a] : a.value;
          r ? R(D) && Js(D, i) : R(D) ? D.includes(i) || D.push(i) : E ? (d[a] = [i], v(a) && (p[a] = d[a])) : (a.value = [i], e.k && (d[e.k] = a.value));
        } else E ? (d[a] = o, v(a) && (p[a] = o)) : I && (a.value = o, e.k && (d[e.k] = o));
      };
      o ? (B.id = -1, de(B, s)) : B();
    }
  }
}
as().requestIdleCallback;
as().cancelIdleCallback;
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
  Or(() => {
    Js(n[t], r);
  }, s);
}
function ds(e, t, s = ce, n = !1) {
  if (s) {
    const r = s[e] || (s[e] = []), i = t.__weh || (t.__weh = (...o) => {
      Ke();
      const l = Lt(s), a = Oe(t, s, e, o);
      return l(), Ge(), a;
    });
    return n ? r.unshift(i) : r.push(i), i;
  }
}
const De = (e) => (t, s = ce) => {
  (!Ft || e === "sp") && ds(e, (...n) => t(...n), s);
}, co = De("bm"), Tr = De("m"), ao = De(
  "bu"
), uo = De("u"), ln = De(
  "bum"
), Or = De("um"), fo = De(
  "sp"
), ho = De("rtg"), po = De("rtc");
function Rr(e, t = ce) {
  ds("ec", e, t);
}
const go = Symbol.for("v-ndc");
function at(e, t, s, n) {
  let r;
  const i = s, o = R(e);
  if (o || Z(e)) {
    const l = o && dt(e);
    let a = !1;
    l && (a = !me(e), e = us(e)), r = new Array(e.length);
    for (let f = 0, d = e.length; f < d; f++)
      r[f] = t(
        a ? se(e[f]) : e[f],
        f,
        void 0,
        i
      );
  } else if (typeof e == "number") {
    r = new Array(e);
    for (let l = 0; l < e; l++)
      r[l] = t(l + 1, l, void 0, i);
  } else if (z(e))
    if (e[Symbol.iterator])
      r = Array.from(
        e,
        (l, a) => t(l, a, void 0, i)
      );
    else {
      const l = Object.keys(e);
      r = new Array(l.length);
      for (let a = 0, f = l.length; a < f; a++) {
        const d = l[a];
        r[a] = t(e[d], d, a, i);
      }
    }
  else
    r = [];
  return r;
}
const Ns = (e) => e ? Qr(e) ? un(e) : Ns(e.parent) : null, Tt = (
  // Move PURE marker to new line to workaround compiler discarding it
  // due to type annotation
  /* @__PURE__ */ re(/* @__PURE__ */ Object.create(null), {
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
    $options: (e) => Pr(e),
    $forceUpdate: (e) => e.f || (e.f = () => {
      rn(e.update);
    }),
    $nextTick: (e) => e.n || (e.n = yr.bind(e.proxy)),
    $watch: (e) => No.bind(e)
  })
), As = (e, t) => e !== G && !e.__isScriptSetup && N(e, t), mo = {
  get({ _: e }, t) {
    if (t === "__v_skip")
      return !0;
    const { ctx: s, setupState: n, data: r, props: i, accessCache: o, type: l, appContext: a } = e;
    let f;
    if (t[0] !== "$") {
      const v = o[t];
      if (v !== void 0)
        switch (v) {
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
        if (r !== G && N(r, t))
          return o[t] = 2, r[t];
        if (
          // only cache other properties when instance has declared (thus stable)
          // props
          (f = e.propsOptions[0]) && N(f, t)
        )
          return o[t] = 3, i[t];
        if (s !== G && N(s, t))
          return o[t] = 4, s[t];
        Ls && (o[t] = 0);
      }
    }
    const d = Tt[t];
    let p, g;
    if (d)
      return t === "$attrs" && te(e.attrs, "get", ""), d(e);
    if (
      // css module (injected by vue-loader)
      (p = l.__cssModules) && (p = p[t])
    )
      return p;
    if (s !== G && N(s, t))
      return o[t] = 4, s[t];
    if (
      // global properties
      g = a.config.globalProperties, N(g, t)
    )
      return g[t];
  },
  set({ _: e }, t, s) {
    const { data: n, setupState: r, ctx: i } = e;
    return As(r, t) ? (r[t] = s, !0) : n !== G && N(n, t) ? (n[t] = s, !0) : N(e.props, t) || t[0] === "$" && t.slice(1) in e ? !1 : (i[t] = s, !0);
  },
  has({
    _: { data: e, setupState: t, accessCache: s, ctx: n, appContext: r, propsOptions: i }
  }, o) {
    let l;
    return !!s[o] || e !== G && N(e, o) || As(t, o) || (l = i[0]) && N(l, o) || N(n, o) || N(Tt, o) || N(r.config.globalProperties, o);
  },
  defineProperty(e, t, s) {
    return s.get != null ? e._.accessCache[t] = 0 : N(s, "value") && this.set(e, t, s.value, null), Reflect.defineProperty(e, t, s);
  }
};
function yn(e) {
  return R(e) ? e.reduce(
    (t, s) => (t[s] = null, t),
    {}
  ) : e;
}
let Ls = !0;
function _o(e) {
  const t = Pr(e), s = e.proxy, n = e.ctx;
  Ls = !1, t.beforeCreate && xn(t.beforeCreate, e, "bc");
  const {
    // state
    data: r,
    computed: i,
    methods: o,
    watch: l,
    provide: a,
    inject: f,
    // lifecycle
    created: d,
    beforeMount: p,
    mounted: g,
    beforeUpdate: v,
    updated: E,
    activated: I,
    deactivated: B,
    beforeDestroy: D,
    beforeUnmount: Y,
    destroyed: X,
    unmounted: T,
    render: Q,
    renderTracked: Fe,
    renderTriggered: we,
    errorCaptured: ke,
    serverPrefetch: Ht,
    // public API
    expose: Je,
    inheritAttrs: mt,
    // assets
    components: jt,
    directives: Bt,
    filters: ms
  } = t;
  if (f && bo(f, n, null), o)
    for (const q in o) {
      const U = o[q];
      M(U) && (n[q] = U.bind(s));
    }
  if (r) {
    const q = r.call(s, s);
    z(q) && (e.data = tn(q));
  }
  if (Ls = !0, i)
    for (const q in i) {
      const U = i[q], ze = M(U) ? U.bind(s, s) : M(U.get) ? U.get.bind(s, s) : Te, Wt = !M(U) && M(U.set) ? U.set.bind(s) : Te, Ye = nt({
        get: ze,
        set: Wt
      });
      Object.defineProperty(n, q, {
        enumerable: !0,
        configurable: !0,
        get: () => Ye.value,
        set: (ve) => Ye.value = ve
      });
    }
  if (l)
    for (const q in l)
      Mr(l[q], n, s, q);
  if (a) {
    const q = M(a) ? a.call(s) : a;
    Reflect.ownKeys(q).forEach((U) => {
      Ao(U, q[U]);
    });
  }
  d && xn(d, e, "c");
  function ie(q, U) {
    R(U) ? U.forEach((ze) => q(ze.bind(s))) : U && q(U.bind(s));
  }
  if (ie(co, p), ie(Tr, g), ie(ao, v), ie(uo, E), ie(io, I), ie(oo, B), ie(Rr, ke), ie(po, Fe), ie(ho, we), ie(ln, Y), ie(Or, T), ie(fo, Ht), R(Je))
    if (Je.length) {
      const q = e.exposed || (e.exposed = {});
      Je.forEach((U) => {
        Object.defineProperty(q, U, {
          get: () => s[U],
          set: (ze) => s[U] = ze
        });
      });
    } else e.exposed || (e.exposed = {});
  Q && e.render === Te && (e.render = Q), mt != null && (e.inheritAttrs = mt), jt && (e.components = jt), Bt && (e.directives = Bt), Ht && Cr(e);
}
function bo(e, t, s = Te) {
  R(e) && (e = Hs(e));
  for (const n in e) {
    const r = e[n];
    let i;
    z(r) ? "default" in r ? i = Jt(
      r.from || n,
      r.default,
      !0
    ) : i = Jt(r.from || n) : i = Jt(r), ne(i) ? Object.defineProperty(t, n, {
      enumerable: !0,
      configurable: !0,
      get: () => i.value,
      set: (o) => i.value = o
    }) : t[n] = i;
  }
}
function xn(e, t, s) {
  Oe(
    R(e) ? e.map((n) => n.bind(t.proxy)) : e.bind(t.proxy),
    t,
    s
  );
}
function Mr(e, t, s, n) {
  let r = n.includes(".") ? qr(s, n) : () => s[n];
  if (Z(e)) {
    const i = t[e];
    M(i) && zt(r, i);
  } else if (M(e))
    zt(r, e.bind(s));
  else if (z(e))
    if (R(e))
      e.forEach((i) => Mr(i, t, s, n));
    else {
      const i = M(e.handler) ? e.handler.bind(s) : t[e.handler];
      M(i) && zt(r, i, e);
    }
}
function Pr(e) {
  const t = e.type, { mixins: s, extends: n } = t, {
    mixins: r,
    optionsCache: i,
    config: { optionMergeStrategies: o }
  } = e.appContext, l = i.get(t);
  let a;
  return l ? a = l : !r.length && !s && !n ? a = t : (a = {}, r.length && r.forEach(
    (f) => ss(a, f, o, !0)
  ), ss(a, t, o)), z(t) && i.set(t, a), a;
}
function ss(e, t, s, n = !1) {
  const { mixins: r, extends: i } = t;
  i && ss(e, i, s, !0), r && r.forEach(
    (o) => ss(e, o, s, !0)
  );
  for (const o in t)
    if (!(n && o === "expose")) {
      const l = wo[o] || s && s[o];
      e[o] = l ? l(e[o], t[o]) : t[o];
    }
  return e;
}
const wo = {
  data: Sn,
  props: An,
  emits: An,
  // objects
  methods: xt,
  computed: xt,
  // lifecycle
  beforeCreate: oe,
  created: oe,
  beforeMount: oe,
  mounted: oe,
  beforeUpdate: oe,
  updated: oe,
  beforeDestroy: oe,
  beforeUnmount: oe,
  destroyed: oe,
  unmounted: oe,
  activated: oe,
  deactivated: oe,
  errorCaptured: oe,
  serverPrefetch: oe,
  // assets
  components: xt,
  directives: xt,
  // watch
  watch: yo,
  // provide / inject
  provide: Sn,
  inject: vo
};
function Sn(e, t) {
  return t ? e ? function() {
    return re(
      M(e) ? e.call(this, this) : e,
      M(t) ? t.call(this, this) : t
    );
  } : t : e;
}
function vo(e, t) {
  return xt(Hs(e), Hs(t));
}
function Hs(e) {
  if (R(e)) {
    const t = {};
    for (let s = 0; s < e.length; s++)
      t[e[s]] = e[s];
    return t;
  }
  return e;
}
function oe(e, t) {
  return e ? [...new Set([].concat(e, t))] : t;
}
function xt(e, t) {
  return e ? re(/* @__PURE__ */ Object.create(null), e, t) : t;
}
function An(e, t) {
  return e ? R(e) && R(t) ? [.../* @__PURE__ */ new Set([...e, ...t])] : re(
    /* @__PURE__ */ Object.create(null),
    yn(e),
    yn(t ?? {})
  ) : t;
}
function yo(e, t) {
  if (!e) return t;
  if (!t) return e;
  const s = re(/* @__PURE__ */ Object.create(null), e);
  for (const n in t)
    s[n] = oe(e[n], t[n]);
  return s;
}
function Dr() {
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
let xo = 0;
function So(e, t) {
  return function(n, r = null) {
    M(n) || (n = re({}, n)), r != null && !z(r) && (r = null);
    const i = Dr(), o = /* @__PURE__ */ new WeakSet(), l = [];
    let a = !1;
    const f = i.app = {
      _uid: xo++,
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
        return o.has(d) || (d && M(d.install) ? (o.add(d), d.install(f, ...p)) : M(d) && (o.add(d), d(f, ...p))), f;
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
        if (!a) {
          const v = f._ceVNode || be(n, r);
          return v.appContext = i, g === !0 ? g = "svg" : g === !1 && (g = void 0), e(v, d, g), a = !0, f._container = d, d.__vue_app__ = f, un(v.component);
        }
      },
      onUnmount(d) {
        l.push(d);
      },
      unmount() {
        a && (Oe(
          l,
          f._instance,
          16
        ), e(null, f._container), delete f._container.__vue_app__);
      },
      provide(d, p) {
        return i.provides[d] = p, f;
      },
      runWithContext(d) {
        const p = pt;
        pt = f;
        try {
          return d();
        } finally {
          pt = p;
        }
      }
    };
    return f;
  };
}
let pt = null;
function Ao(e, t) {
  if (ce) {
    let s = ce.provides;
    const n = ce.parent && ce.parent.provides;
    n === s && (s = ce.provides = Object.create(n)), s[e] = t;
  }
}
function Jt(e, t, s = !1) {
  const n = ce || Ee;
  if (n || pt) {
    const r = pt ? pt._context.provides : n ? n.parent == null ? n.vnode.appContext && n.vnode.appContext.provides : n.parent.provides : void 0;
    if (r && e in r)
      return r[e];
    if (arguments.length > 1)
      return s && M(t) ? t.call(n && n.proxy) : t;
  }
}
const Fr = {}, kr = () => Object.create(Fr), Nr = (e) => Object.getPrototypeOf(e) === Fr;
function Io(e, t, s, n = !1) {
  const r = {}, i = kr();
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
  } = e, l = k(r), [a] = e.propsOptions;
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
        const v = t[g];
        if (a)
          if (N(i, g))
            v !== i[g] && (i[g] = v, f = !0);
          else {
            const E = We(g);
            r[E] = js(
              a,
              l,
              E,
              v,
              e,
              !1
            );
          }
        else
          v !== i[g] && (i[g] = v, f = !0);
      }
    }
  } else {
    Lr(e, t, r, i) && (f = !0);
    let d;
    for (const p in l)
      (!t || // for camelCase
      !N(t, p) && // it's possible the original props was passed in as kebab-case
      // and converted to camelCase (#955)
      ((d = ot(p)) === p || !N(t, d))) && (a ? s && // for camelCase
      (s[p] !== void 0 || // for kebab-case
      s[d] !== void 0) && (r[p] = js(
        a,
        l,
        p,
        void 0,
        e,
        !0
      )) : delete r[p]);
    if (i !== l)
      for (const p in i)
        (!t || !N(t, p)) && (delete i[p], f = !0);
  }
  f && Pe(e.attrs, "set", "");
}
function Lr(e, t, s, n) {
  const [r, i] = e.propsOptions;
  let o = !1, l;
  if (t)
    for (let a in t) {
      if (It(a))
        continue;
      const f = t[a];
      let d;
      r && N(r, d = We(a)) ? !i || !i.includes(d) ? s[d] = f : (l || (l = {}))[d] = f : hs(e.emitsOptions, a) || (!(a in n) || f !== n[a]) && (n[a] = f, o = !0);
    }
  if (i) {
    const a = k(s), f = l || G;
    for (let d = 0; d < i.length; d++) {
      const p = i[d];
      s[p] = js(
        r,
        a,
        p,
        f[p],
        e,
        !N(f, p)
      );
    }
  }
  return o;
}
function js(e, t, s, n, r, i) {
  const o = e[s];
  if (o != null) {
    const l = N(o, "default");
    if (l && n === void 0) {
      const a = o.default;
      if (o.type !== Function && !o.skipFactory && M(a)) {
        const { propsDefaults: f } = r;
        if (s in f)
          n = f[s];
        else {
          const d = Lt(r);
          n = f[s] = a.call(
            null,
            t
          ), d();
        }
      } else
        n = a;
      r.ce && r.ce._setProp(s, n);
    }
    o[
      0
      /* shouldCast */
    ] && (i && !l ? n = !1 : o[
      1
      /* shouldCastTrue */
    ] && (n === "" || n === ot(s)) && (n = !0));
  }
  return n;
}
const $o = /* @__PURE__ */ new WeakMap();
function Hr(e, t, s = !1) {
  const n = s ? $o : t.propsCache, r = n.get(e);
  if (r)
    return r;
  const i = e.props, o = {}, l = [];
  let a = !1;
  if (!M(e)) {
    const d = (p) => {
      a = !0;
      const [g, v] = Hr(p, t, !0);
      re(o, g), v && l.push(...v);
    };
    !s && t.mixins.length && t.mixins.forEach(d), e.extends && d(e.extends), e.mixins && e.mixins.forEach(d);
  }
  if (!i && !a)
    return z(e) && n.set(e, ut), ut;
  if (R(i))
    for (let d = 0; d < i.length; d++) {
      const p = We(i[d]);
      In(p) && (o[p] = G);
    }
  else if (i)
    for (const d in i) {
      const p = We(d);
      if (In(p)) {
        const g = i[d], v = o[p] = R(g) || M(g) ? { type: g } : re({}, g), E = v.type;
        let I = !1, B = !0;
        if (R(E))
          for (let D = 0; D < E.length; ++D) {
            const Y = E[D], X = M(Y) && Y.name;
            if (X === "Boolean") {
              I = !0;
              break;
            } else X === "String" && (B = !1);
          }
        else
          I = M(E) && E.name === "Boolean";
        v[
          0
          /* shouldCast */
        ] = I, v[
          1
          /* shouldCastTrue */
        ] = B, (I || N(v, "default")) && l.push(p);
      }
    }
  const f = [o, l];
  return z(e) && n.set(e, f), f;
}
function In(e) {
  return e[0] !== "$" && !It(e);
}
const jr = (e) => e[0] === "_" || e === "$stable", cn = (e) => R(e) ? e.map(Ce) : [Ce(e)], Eo = (e, t, s) => {
  if (t._n)
    return t;
  const n = so((...r) => cn(t(...r)), s);
  return n._c = !1, n;
}, Br = (e, t, s) => {
  const n = e._ctx;
  for (const r in e) {
    if (jr(r)) continue;
    const i = e[r];
    if (M(i))
      t[r] = Eo(r, i, n);
    else if (i != null) {
      const o = cn(i);
      t[r] = () => o;
    }
  }
}, Wr = (e, t) => {
  const s = cn(t);
  e.slots.default = () => s;
}, Ur = (e, t, s) => {
  for (const n in t)
    (s || n !== "_") && (e[n] = t[n]);
}, To = (e, t, s) => {
  const n = e.slots = kr();
  if (e.vnode.shapeFlag & 32) {
    const r = t._;
    r ? (Ur(n, t, s), s && Qn(n, "_", r, !0)) : Br(t, n);
  } else t && Wr(e, t);
}, Oo = (e, t, s) => {
  const { vnode: n, slots: r } = e;
  let i = !0, o = G;
  if (n.shapeFlag & 32) {
    const l = t._;
    l ? s && l === 1 ? i = !1 : Ur(r, t, s) : (i = !t.$stable, Br(t, r)), o = t;
  } else t && (Wr(e, t), o = { default: 1 });
  if (i)
    for (const l in r)
      !jr(l) && o[l] == null && delete r[l];
}, de = Vo;
function Ro(e) {
  return Mo(e);
}
function Mo(e, t) {
  const s = as();
  s.__VUE__ = !0;
  const {
    insert: n,
    remove: r,
    patchProp: i,
    createElement: o,
    createText: l,
    createComment: a,
    setText: f,
    setElementText: d,
    parentNode: p,
    nextSibling: g,
    setScopeId: v = Te,
    insertStaticContent: E
  } = e, I = (c, u, h, b = null, m = null, _ = null, S = void 0, x = null, y = !!u.dynamicChildren) => {
    if (c === u)
      return;
    c && !yt(c, u) && (b = Ut(c), ve(c, m, _, !0), c = null), u.patchFlag === -2 && (y = !1, u.dynamicChildren = null);
    const { type: w, ref: $, shapeFlag: A } = u;
    switch (w) {
      case ps:
        B(c, u, h, b);
        break;
      case it:
        D(c, u, h, b);
        break;
      case Cs:
        c == null && Y(u, h, b, S);
        break;
      case ee:
        jt(
          c,
          u,
          h,
          b,
          m,
          _,
          S,
          x,
          y
        );
        break;
      default:
        A & 1 ? Q(
          c,
          u,
          h,
          b,
          m,
          _,
          S,
          x,
          y
        ) : A & 6 ? Bt(
          c,
          u,
          h,
          b,
          m,
          _,
          S,
          x,
          y
        ) : (A & 64 || A & 128) && w.process(
          c,
          u,
          h,
          b,
          m,
          _,
          S,
          x,
          y,
          bt
        );
    }
    $ != null && m && ts($, c && c.ref, _, u || c, !u);
  }, B = (c, u, h, b) => {
    if (c == null)
      n(
        u.el = l(u.children),
        h,
        b
      );
    else {
      const m = u.el = c.el;
      u.children !== c.children && f(m, u.children);
    }
  }, D = (c, u, h, b) => {
    c == null ? n(
      u.el = a(u.children || ""),
      h,
      b
    ) : u.el = c.el;
  }, Y = (c, u, h, b) => {
    [c.el, c.anchor] = E(
      c.children,
      u,
      h,
      b,
      c.el,
      c.anchor
    );
  }, X = ({ el: c, anchor: u }, h, b) => {
    let m;
    for (; c && c !== u; )
      m = g(c), n(c, h, b), c = m;
    n(u, h, b);
  }, T = ({ el: c, anchor: u }) => {
    let h;
    for (; c && c !== u; )
      h = g(c), r(c), c = h;
    r(u);
  }, Q = (c, u, h, b, m, _, S, x, y) => {
    u.type === "svg" ? S = "svg" : u.type === "math" && (S = "mathml"), c == null ? Fe(
      u,
      h,
      b,
      m,
      _,
      S,
      x,
      y
    ) : Ht(
      c,
      u,
      m,
      _,
      S,
      x,
      y
    );
  }, Fe = (c, u, h, b, m, _, S, x) => {
    let y, w;
    const { props: $, shapeFlag: A, transition: C, dirs: O } = c;
    if (y = c.el = o(
      c.type,
      _,
      $ && $.is,
      $
    ), A & 8 ? d(y, c.children) : A & 16 && ke(
      c.children,
      y,
      null,
      b,
      m,
      Is(c, _),
      S,
      x
    ), O && Xe(c, null, b, "created"), we(y, c, c.scopeId, S, b), $) {
      for (const V in $)
        V !== "value" && !It(V) && i(y, V, null, $[V], _, b);
      "value" in $ && i(y, "value", null, $.value, _), (w = $.onVnodeBeforeMount) && Ae(w, b, c);
    }
    O && Xe(c, null, b, "beforeMount");
    const F = Po(m, C);
    F && C.beforeEnter(y), n(y, u, h), ((w = $ && $.onVnodeMounted) || F || O) && de(() => {
      w && Ae(w, b, c), F && C.enter(y), O && Xe(c, null, b, "mounted");
    }, m);
  }, we = (c, u, h, b, m) => {
    if (h && v(c, h), b)
      for (let _ = 0; _ < b.length; _++)
        v(c, b[_]);
    if (m) {
      let _ = m.subTree;
      if (u === _ || zr(_.type) && (_.ssContent === u || _.ssFallback === u)) {
        const S = m.vnode;
        we(
          c,
          S,
          S.scopeId,
          S.slotScopeIds,
          m.parent
        );
      }
    }
  }, ke = (c, u, h, b, m, _, S, x, y = 0) => {
    for (let w = y; w < c.length; w++) {
      const $ = c[w] = x ? Le(c[w]) : Ce(c[w]);
      I(
        null,
        $,
        u,
        h,
        b,
        m,
        _,
        S,
        x
      );
    }
  }, Ht = (c, u, h, b, m, _, S) => {
    const x = u.el = c.el;
    let { patchFlag: y, dynamicChildren: w, dirs: $ } = u;
    y |= c.patchFlag & 16;
    const A = c.props || G, C = u.props || G;
    let O;
    if (h && Ze(h, !1), (O = C.onVnodeBeforeUpdate) && Ae(O, h, u, c), $ && Xe(u, c, h, "beforeUpdate"), h && Ze(h, !0), (A.innerHTML && C.innerHTML == null || A.textContent && C.textContent == null) && d(x, ""), w ? Je(
      c.dynamicChildren,
      w,
      x,
      h,
      b,
      Is(u, m),
      _
    ) : S || U(
      c,
      u,
      x,
      null,
      h,
      b,
      Is(u, m),
      _,
      !1
    ), y > 0) {
      if (y & 16)
        mt(x, A, C, h, m);
      else if (y & 2 && A.class !== C.class && i(x, "class", null, C.class, m), y & 4 && i(x, "style", A.style, C.style, m), y & 8) {
        const F = u.dynamicProps;
        for (let V = 0; V < F.length; V++) {
          const L = F[V], ue = A[L], ae = C[L];
          (ae !== ue || L === "value") && i(x, L, ue, ae, m, h);
        }
      }
      y & 1 && c.children !== u.children && d(x, u.children);
    } else !S && w == null && mt(x, A, C, h, m);
    ((O = C.onVnodeUpdated) || $) && de(() => {
      O && Ae(O, h, u, c), $ && Xe(u, c, h, "updated");
    }, b);
  }, Je = (c, u, h, b, m, _, S) => {
    for (let x = 0; x < u.length; x++) {
      const y = c[x], w = u[x], $ = (
        // oldVNode may be an errored async setup() component inside Suspense
        // which will not have a mounted element
        y.el && // - In the case of a Fragment, we need to provide the actual parent
        // of the Fragment itself so it can move its children.
        (y.type === ee || // - In the case of different nodes, there is going to be a replacement
        // which also requires the correct parent container
        !yt(y, w) || // - In the case of a component, it could contain anything.
        y.shapeFlag & 70) ? p(y.el) : (
          // In other cases, the parent container is not actually used so we
          // just pass the block element here to avoid a DOM parentNode call.
          h
        )
      );
      I(
        y,
        w,
        $,
        null,
        b,
        m,
        _,
        S,
        !0
      );
    }
  }, mt = (c, u, h, b, m) => {
    if (u !== h) {
      if (u !== G)
        for (const _ in u)
          !It(_) && !(_ in h) && i(
            c,
            _,
            u[_],
            null,
            m,
            b
          );
      for (const _ in h) {
        if (It(_)) continue;
        const S = h[_], x = u[_];
        S !== x && _ !== "value" && i(c, _, x, S, m, b);
      }
      "value" in h && i(c, "value", u.value, h.value, m);
    }
  }, jt = (c, u, h, b, m, _, S, x, y) => {
    const w = u.el = c ? c.el : l(""), $ = u.anchor = c ? c.anchor : l("");
    let { patchFlag: A, dynamicChildren: C, slotScopeIds: O } = u;
    O && (x = x ? x.concat(O) : O), c == null ? (n(w, h, b), n($, h, b), ke(
      // #10007
      // such fragment like `<></>` will be compiled into
      // a fragment which doesn't have a children.
      // In this case fallback to an empty array
      u.children || [],
      h,
      $,
      m,
      _,
      S,
      x,
      y
    )) : A > 0 && A & 64 && C && // #2715 the previous fragment could've been a BAILed one as a result
    // of renderSlot() with no valid children
    c.dynamicChildren ? (Je(
      c.dynamicChildren,
      C,
      h,
      m,
      _,
      S,
      x
    ), // #2080 if the stable fragment has a key, it's a <template v-for> that may
    //  get moved around. Make sure all root level vnodes inherit el.
    // #2134 or if it's a component root, it may also get moved around
    // as the component is being moved.
    (u.key != null || m && u === m.subTree) && Vr(
      c,
      u,
      !0
      /* shallow */
    )) : U(
      c,
      u,
      h,
      $,
      m,
      _,
      S,
      x,
      y
    );
  }, Bt = (c, u, h, b, m, _, S, x, y) => {
    u.slotScopeIds = x, c == null ? u.shapeFlag & 512 ? m.ctx.activate(
      u,
      h,
      b,
      S,
      y
    ) : ms(
      u,
      h,
      b,
      m,
      _,
      S,
      y
    ) : dn(c, u, y);
  }, ms = (c, u, h, b, m, _, S) => {
    const x = c.component = Xo(
      c,
      b,
      m
    );
    if ($r(c) && (x.ctx.renderer = bt), Zo(x, !1, S), x.asyncDep) {
      if (m && m.registerDep(x, ie, S), !c.el) {
        const y = x.subTree = be(it);
        D(null, y, u, h);
      }
    } else
      ie(
        x,
        c,
        u,
        h,
        m,
        _,
        S
      );
  }, dn = (c, u, h) => {
    const b = u.component = c.component;
    if (Wo(c, u, h))
      if (b.asyncDep && !b.asyncResolved) {
        q(b, u, h);
        return;
      } else
        b.next = u, b.update();
    else
      u.el = c.el, b.vnode = u;
  }, ie = (c, u, h, b, m, _, S) => {
    const x = () => {
      if (c.isMounted) {
        let { next: A, bu: C, u: O, parent: F, vnode: V } = c;
        {
          const xe = Kr(c);
          if (xe) {
            A && (A.el = V.el, q(c, A, S)), xe.asyncDep.then(() => {
              c.isUnmounted || x();
            });
            return;
          }
        }
        let L = A, ue;
        Ze(c, !1), A ? (A.el = V.el, q(c, A, S)) : A = V, C && ws(C), (ue = A.props && A.props.onVnodeBeforeUpdate) && Ae(ue, F, A, V), Ze(c, !0);
        const ae = $n(c), ye = c.subTree;
        c.subTree = ae, I(
          ye,
          ae,
          // parent may have changed if it's in a teleport
          p(ye.el),
          // anchor may have changed if it's in a fragment
          Ut(ye),
          c,
          m,
          _
        ), A.el = ae.el, L === null && Uo(c, ae.el), O && de(O, m), (ue = A.props && A.props.onVnodeUpdated) && de(
          () => Ae(ue, F, A, V),
          m
        );
      } else {
        let A;
        const { el: C, props: O } = u, { bm: F, m: V, parent: L, root: ue, type: ae } = c, ye = Et(u);
        Ze(c, !1), F && ws(F), !ye && (A = O && O.onVnodeBeforeMount) && Ae(A, L, u), Ze(c, !0);
        {
          ue.ce && ue.ce._injectChildStyle(ae);
          const xe = c.subTree = $n(c);
          I(
            null,
            xe,
            h,
            b,
            c,
            m,
            _
          ), u.el = xe.el;
        }
        if (V && de(V, m), !ye && (A = O && O.onVnodeMounted)) {
          const xe = u;
          de(
            () => Ae(A, L, xe),
            m
          );
        }
        (u.shapeFlag & 256 || L && Et(L.vnode) && L.vnode.shapeFlag & 256) && c.a && de(c.a, m), c.isMounted = !0, u = h = b = null;
      }
    };
    c.scope.on();
    const y = c.effect = new nr(x);
    c.scope.off();
    const w = c.update = y.run.bind(y), $ = c.job = y.runIfDirty.bind(y);
    $.i = c, $.id = c.uid, y.scheduler = () => rn($), Ze(c, !0), w();
  }, q = (c, u, h) => {
    u.component = c;
    const b = c.vnode.props;
    c.vnode = u, c.next = null, Co(c, u.props, b, h), Oo(c, u.children, h), Ke(), vn(c), Ge();
  }, U = (c, u, h, b, m, _, S, x, y = !1) => {
    const w = c && c.children, $ = c ? c.shapeFlag : 0, A = u.children, { patchFlag: C, shapeFlag: O } = u;
    if (C > 0) {
      if (C & 128) {
        Wt(
          w,
          A,
          h,
          b,
          m,
          _,
          S,
          x,
          y
        );
        return;
      } else if (C & 256) {
        ze(
          w,
          A,
          h,
          b,
          m,
          _,
          S,
          x,
          y
        );
        return;
      }
    }
    O & 8 ? ($ & 16 && _t(w, m, _), A !== w && d(h, A)) : $ & 16 ? O & 16 ? Wt(
      w,
      A,
      h,
      b,
      m,
      _,
      S,
      x,
      y
    ) : _t(w, m, _, !0) : ($ & 8 && d(h, ""), O & 16 && ke(
      A,
      h,
      b,
      m,
      _,
      S,
      x,
      y
    ));
  }, ze = (c, u, h, b, m, _, S, x, y) => {
    c = c || ut, u = u || ut;
    const w = c.length, $ = u.length, A = Math.min(w, $);
    let C;
    for (C = 0; C < A; C++) {
      const O = u[C] = y ? Le(u[C]) : Ce(u[C]);
      I(
        c[C],
        O,
        h,
        null,
        m,
        _,
        S,
        x,
        y
      );
    }
    w > $ ? _t(
      c,
      m,
      _,
      !0,
      !1,
      A
    ) : ke(
      u,
      h,
      b,
      m,
      _,
      S,
      x,
      y,
      A
    );
  }, Wt = (c, u, h, b, m, _, S, x, y) => {
    let w = 0;
    const $ = u.length;
    let A = c.length - 1, C = $ - 1;
    for (; w <= A && w <= C; ) {
      const O = c[w], F = u[w] = y ? Le(u[w]) : Ce(u[w]);
      if (yt(O, F))
        I(
          O,
          F,
          h,
          null,
          m,
          _,
          S,
          x,
          y
        );
      else
        break;
      w++;
    }
    for (; w <= A && w <= C; ) {
      const O = c[A], F = u[C] = y ? Le(u[C]) : Ce(u[C]);
      if (yt(O, F))
        I(
          O,
          F,
          h,
          null,
          m,
          _,
          S,
          x,
          y
        );
      else
        break;
      A--, C--;
    }
    if (w > A) {
      if (w <= C) {
        const O = C + 1, F = O < $ ? u[O].el : b;
        for (; w <= C; )
          I(
            null,
            u[w] = y ? Le(u[w]) : Ce(u[w]),
            h,
            F,
            m,
            _,
            S,
            x,
            y
          ), w++;
      }
    } else if (w > C)
      for (; w <= A; )
        ve(c[w], m, _, !0), w++;
    else {
      const O = w, F = w, V = /* @__PURE__ */ new Map();
      for (w = F; w <= C; w++) {
        const fe = u[w] = y ? Le(u[w]) : Ce(u[w]);
        fe.key != null && V.set(fe.key, w);
      }
      let L, ue = 0;
      const ae = C - F + 1;
      let ye = !1, xe = 0;
      const wt = new Array(ae);
      for (w = 0; w < ae; w++) wt[w] = 0;
      for (w = O; w <= A; w++) {
        const fe = c[w];
        if (ue >= ae) {
          ve(fe, m, _, !0);
          continue;
        }
        let Se;
        if (fe.key != null)
          Se = V.get(fe.key);
        else
          for (L = F; L <= C; L++)
            if (wt[L - F] === 0 && yt(fe, u[L])) {
              Se = L;
              break;
            }
        Se === void 0 ? ve(fe, m, _, !0) : (wt[Se - F] = w + 1, Se >= xe ? xe = Se : ye = !0, I(
          fe,
          u[Se],
          h,
          null,
          m,
          _,
          S,
          x,
          y
        ), ue++);
      }
      const gn = ye ? Do(wt) : ut;
      for (L = gn.length - 1, w = ae - 1; w >= 0; w--) {
        const fe = F + w, Se = u[fe], mn = fe + 1 < $ ? u[fe + 1].el : b;
        wt[w] === 0 ? I(
          null,
          Se,
          h,
          mn,
          m,
          _,
          S,
          x,
          y
        ) : ye && (L < 0 || w !== gn[L] ? Ye(Se, h, mn, 2) : L--);
      }
    }
  }, Ye = (c, u, h, b, m = null) => {
    const { el: _, type: S, transition: x, children: y, shapeFlag: w } = c;
    if (w & 6) {
      Ye(c.component.subTree, u, h, b);
      return;
    }
    if (w & 128) {
      c.suspense.move(u, h, b);
      return;
    }
    if (w & 64) {
      S.move(c, u, h, bt);
      return;
    }
    if (S === ee) {
      n(_, u, h);
      for (let A = 0; A < y.length; A++)
        Ye(y[A], u, h, b);
      n(c.anchor, u, h);
      return;
    }
    if (S === Cs) {
      X(c, u, h);
      return;
    }
    if (b !== 2 && w & 1 && x)
      if (b === 0)
        x.beforeEnter(_), n(_, u, h), de(() => x.enter(_), m);
      else {
        const { leave: A, delayLeave: C, afterLeave: O } = x, F = () => n(_, u, h), V = () => {
          A(_, () => {
            F(), O && O();
          });
        };
        C ? C(_, F, V) : V();
      }
    else
      n(_, u, h);
  }, ve = (c, u, h, b = !1, m = !1) => {
    const {
      type: _,
      props: S,
      ref: x,
      children: y,
      dynamicChildren: w,
      shapeFlag: $,
      patchFlag: A,
      dirs: C,
      cacheIndex: O
    } = c;
    if (A === -2 && (m = !1), x != null && ts(x, null, h, c, !0), O != null && (u.renderCache[O] = void 0), $ & 256) {
      u.ctx.deactivate(c);
      return;
    }
    const F = $ & 1 && C, V = !Et(c);
    let L;
    if (V && (L = S && S.onVnodeBeforeUnmount) && Ae(L, u, c), $ & 6)
      ai(c.component, h, b);
    else {
      if ($ & 128) {
        c.suspense.unmount(h, b);
        return;
      }
      F && Xe(c, null, u, "beforeUnmount"), $ & 64 ? c.type.remove(
        c,
        u,
        h,
        bt,
        b
      ) : w && // #5154
      // when v-once is used inside a block, setBlockTracking(-1) marks the
      // parent block with hasOnce: true
      // so that it doesn't take the fast path during unmount - otherwise
      // components nested in v-once are never unmounted.
      !w.hasOnce && // #1153: fast path should not be taken for non-stable (v-for) fragments
      (_ !== ee || A > 0 && A & 64) ? _t(
        w,
        u,
        h,
        !1,
        !0
      ) : (_ === ee && A & 384 || !m && $ & 16) && _t(y, u, h), b && hn(c);
    }
    (V && (L = S && S.onVnodeUnmounted) || F) && de(() => {
      L && Ae(L, u, c), F && Xe(c, null, u, "unmounted");
    }, h);
  }, hn = (c) => {
    const { type: u, el: h, anchor: b, transition: m } = c;
    if (u === ee) {
      ci(h, b);
      return;
    }
    if (u === Cs) {
      T(c);
      return;
    }
    const _ = () => {
      r(h), m && !m.persisted && m.afterLeave && m.afterLeave();
    };
    if (c.shapeFlag & 1 && m && !m.persisted) {
      const { leave: S, delayLeave: x } = m, y = () => S(h, _);
      x ? x(c.el, _, y) : y();
    } else
      _();
  }, ci = (c, u) => {
    let h;
    for (; c !== u; )
      h = g(c), r(c), c = h;
    r(u);
  }, ai = (c, u, h) => {
    const { bum: b, scope: m, job: _, subTree: S, um: x, m: y, a: w } = c;
    Cn(y), Cn(w), b && ws(b), m.stop(), _ && (_.flags |= 8, ve(S, c, u, h)), x && de(x, u), de(() => {
      c.isUnmounted = !0;
    }, u), u && u.pendingBranch && !u.isUnmounted && c.asyncDep && !c.asyncResolved && c.suspenseId === u.pendingId && (u.deps--, u.deps === 0 && u.resolve());
  }, _t = (c, u, h, b = !1, m = !1, _ = 0) => {
    for (let S = _; S < c.length; S++)
      ve(c[S], u, h, b, m);
  }, Ut = (c) => {
    if (c.shapeFlag & 6)
      return Ut(c.component.subTree);
    if (c.shapeFlag & 128)
      return c.suspense.next();
    const u = g(c.anchor || c.el), h = u && u[no];
    return h ? g(h) : u;
  };
  let _s = !1;
  const pn = (c, u, h) => {
    c == null ? u._vnode && ve(u._vnode, null, null, !0) : I(
      u._vnode || null,
      c,
      u,
      null,
      null,
      null,
      h
    ), u._vnode = c, _s || (_s = !0, vn(), Sr(), _s = !1);
  }, bt = {
    p: I,
    um: ve,
    m: Ye,
    r: hn,
    mt: ms,
    mc: ke,
    pc: U,
    pbc: Je,
    n: Ut,
    o: e
  };
  return {
    render: pn,
    hydrate: void 0,
    createApp: So(pn)
  };
}
function Is({ type: e, props: t }, s) {
  return s === "svg" && e === "foreignObject" || s === "mathml" && e === "annotation-xml" && t && t.encoding && t.encoding.includes("html") ? void 0 : s;
}
function Ze({ effect: e, job: t }, s) {
  s ? (e.flags |= 32, t.flags |= 4) : (e.flags &= -33, t.flags &= -5);
}
function Po(e, t) {
  return (!e || e && !e.pendingBranch) && t && !t.persisted;
}
function Vr(e, t, s = !1) {
  const n = e.children, r = t.children;
  if (R(n) && R(r))
    for (let i = 0; i < n.length; i++) {
      const o = n[i];
      let l = r[i];
      l.shapeFlag & 1 && !l.dynamicChildren && ((l.patchFlag <= 0 || l.patchFlag === 32) && (l = r[i] = Le(r[i]), l.el = o.el), !s && l.patchFlag !== -2 && Vr(o, l)), l.type === ps && (l.el = o.el);
    }
}
function Do(e) {
  const t = e.slice(), s = [0];
  let n, r, i, o, l;
  const a = e.length;
  for (n = 0; n < a; n++) {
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
const Fo = Symbol.for("v-scx"), ko = () => Jt(Fo);
function zt(e, t, s) {
  return Gr(e, t, s);
}
function Gr(e, t, s = G) {
  const { immediate: n, deep: r, flush: i, once: o } = s, l = re({}, s), a = t && n || !t && i !== "post";
  let f;
  if (Ft) {
    if (i === "sync") {
      const v = ko();
      f = v.__watcherHandles || (v.__watcherHandles = []);
    } else if (!a) {
      const v = () => {
      };
      return v.stop = Te, v.resume = Te, v.pause = Te, v;
    }
  }
  const d = ce;
  l.call = (v, E, I) => Oe(v, d, E, I);
  let p = !1;
  i === "post" ? l.scheduler = (v) => {
    de(v, d && d.suspense);
  } : i !== "sync" && (p = !0, l.scheduler = (v, E) => {
    E ? v() : rn(v);
  }), l.augmentJob = (v) => {
    t && (v.flags |= 4), p && (v.flags |= 2, d && (v.id = d.uid, v.i = d));
  };
  const g = Zi(e, t, l);
  return Ft && (f ? f.push(g) : a && g()), g;
}
function No(e, t, s) {
  const n = this.proxy, r = Z(e) ? e.includes(".") ? qr(n, e) : () => n[e] : e.bind(n, n);
  let i;
  M(t) ? i = t : (i = t.handler, s = t);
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
const Lo = (e, t) => t === "modelValue" || t === "model-value" ? e.modelModifiers : e[`${t}Modifiers`] || e[`${We(t)}Modifiers`] || e[`${ot(t)}Modifiers`];
function Ho(e, t, ...s) {
  if (e.isUnmounted) return;
  const n = e.vnode.props || G;
  let r = s;
  const i = t.startsWith("update:"), o = i && Lo(n, t.slice(7));
  o && (o.trim && (r = s.map((d) => Z(d) ? d.trim() : d)), o.number && (r = s.map(_i)));
  let l, a = n[l = bs(t)] || // also try camelCase event handler (#2249)
  n[l = bs(We(t))];
  !a && i && (a = n[l = bs(ot(t))]), a && Oe(
    a,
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
    e.emitted[l] = !0, Oe(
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
  if (!M(e)) {
    const a = (f) => {
      const d = Jr(f, t, !0);
      d && (l = !0, re(o, d));
    };
    !s && t.mixins.length && t.mixins.forEach(a), e.extends && a(e.extends), e.mixins && e.mixins.forEach(a);
  }
  return !i && !l ? (z(e) && n.set(e, null), null) : (R(i) ? i.forEach((a) => o[a] = null) : re(o, i), z(e) && n.set(e, o), o);
}
function hs(e, t) {
  return !e || !os(t) ? !1 : (t = t.slice(2).replace(/Once$/, ""), N(e, t[0].toLowerCase() + t.slice(1)) || N(e, ot(t)) || N(e, t));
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
    emit: a,
    render: f,
    renderCache: d,
    props: p,
    data: g,
    setupState: v,
    ctx: E,
    inheritAttrs: I
  } = e, B = es(e);
  let D, Y;
  try {
    if (s.shapeFlag & 4) {
      const T = r || n, Q = T;
      D = Ce(
        f.call(
          Q,
          T,
          d,
          p,
          v,
          g,
          E
        )
      ), Y = l;
    } else {
      const T = t;
      D = Ce(
        T.length > 1 ? T(
          p,
          { attrs: l, slots: o, emit: a }
        ) : T(
          p,
          null
        )
      ), Y = t.props ? l : jo(l);
    }
  } catch (T) {
    Ot.length = 0, fs(T, e, 1), D = be(it);
  }
  let X = D;
  if (Y && I !== !1) {
    const T = Object.keys(Y), { shapeFlag: Q } = X;
    T.length && Q & 7 && (i && T.some(qs) && (Y = Bo(
      Y,
      i
    )), X = gt(X, Y, !1, !0));
  }
  return s.dirs && (X = gt(X, null, !1, !0), X.dirs = X.dirs ? X.dirs.concat(s.dirs) : s.dirs), s.transition && on(X, s.transition), D = X, es(B), D;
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
  const { props: n, children: r, component: i } = e, { props: o, children: l, patchFlag: a } = t, f = i.emitsOptions;
  if (t.dirs || t.transition)
    return !0;
  if (s && a >= 0) {
    if (a & 1024)
      return !0;
    if (a & 16)
      return n ? En(n, o, f) : !!o;
    if (a & 8) {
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
  t && t.pendingBranch ? R(e) ? t.effects.push(...e) : t.effects.push(e) : to(e);
}
const ee = Symbol.for("v-fgt"), ps = Symbol.for("v-txt"), it = Symbol.for("v-cmt"), Cs = Symbol.for("v-stc"), Ot = [];
let ge = null;
function P(e = !1) {
  Ot.push(ge = e ? null : []);
}
function Ko() {
  Ot.pop(), ge = Ot[Ot.length - 1] || null;
}
let Dt = 1;
function Tn(e, t = !1) {
  Dt += e, e < 0 && ge && t && (ge.hasOnce = !0);
}
function Yr(e) {
  return e.dynamicChildren = Dt > 0 ? ge || ut : null, Ko(), Dt > 0 && ge && ge.push(e), e;
}
function j(e, t, s, n, r, i) {
  return Yr(
    H(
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
function tt(e, t, s, n, r) {
  return Yr(
    be(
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
function yt(e, t) {
  return e.type === t.type && e.key === t.key;
}
const Zr = ({ key: e }) => e ?? null, Yt = ({
  ref: e,
  ref_key: t,
  ref_for: s
}) => (typeof e == "number" && (e = "" + e), e != null ? Z(e) || ne(e) || M(e) ? { i: Ee, r: e, k: t, f: !!s } : e : null);
function H(e, t = null, s = null, n = 0, r = null, i = e === ee ? 0 : 1, o = !1, l = !1) {
  const a = {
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
    ctx: Ee
  };
  return l ? (an(a, s), i & 128 && e.normalize(a)) : s && (a.shapeFlag |= Z(s) ? 8 : 16), Dt > 0 && // avoid a block node from tracking itself
  !o && // has current parent block
  ge && // presence of a patch flag indicates this node needs patching on updates.
  // component nodes also should always be patched, because even if the
  // component doesn't need to update, it needs to persist the instance on to
  // the next vnode so that it can be properly unmounted later.
  (a.patchFlag > 0 || i & 6) && // the EVENTS flag is only for hydration and if it is the only flag, the
  // vnode should not be considered dynamic due to handler caching.
  a.patchFlag !== 32 && ge.push(a), a;
}
const be = Go;
function Go(e, t = null, s = null, n = 0, r = null, i = !1) {
  if ((!e || e === go) && (e = it), Xr(e)) {
    const l = gt(
      e,
      t,
      !0
      /* mergeRef: true */
    );
    return s && an(l, s), Dt > 0 && !i && ge && (l.shapeFlag & 6 ? ge[ge.indexOf(e)] = l : ge.push(l)), l.patchFlag = -2, l;
  }
  if (sl(e) && (e = e.__vccOpts), t) {
    t = qo(t);
    let { class: l, style: a } = t;
    l && !Z(l) && (t.class = Ve(l)), z(a) && (nn(a) && !R(a) && (a = re({}, a)), t.style = pe(a));
  }
  const o = Z(e) ? 1 : zr(e) ? 128 : ro(e) ? 64 : z(e) ? 4 : M(e) ? 2 : 0;
  return H(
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
  return e ? nn(e) || Nr(e) ? re({}, e) : e : null;
}
function gt(e, t, s = !1, n = !1) {
  const { props: r, ref: i, patchFlag: o, children: l, transition: a } = e, f = t ? Jo(r || {}, t) : r, d = {
    __v_isVNode: !0,
    __v_skip: !0,
    type: e.type,
    props: f,
    key: f && Zr(f),
    ref: t && t.ref ? (
      // #2078 in the case of <component :is="vnode" ref="extra"/>
      // if the vnode itself already has a ref, cloneVNode will need to merge
      // the refs so the single vnode can be set on multiple refs
      s && i ? R(i) ? i.concat(Yt(t)) : [i, Yt(t)] : Yt(t)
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
    patchFlag: t && e.type !== ee ? o === -1 ? 16 : o | 16 : o,
    dynamicProps: e.dynamicProps,
    dynamicChildren: e.dynamicChildren,
    appContext: e.appContext,
    dirs: e.dirs,
    transition: a,
    // These should technically only be non-null on mounted VNodes. However,
    // they *should* be copied for kept-alive vnodes. So we just always copy
    // them since them being non-null during a mount doesn't affect the logic as
    // they will simply be overwritten.
    component: e.component,
    suspense: e.suspense,
    ssContent: e.ssContent && gt(e.ssContent),
    ssFallback: e.ssFallback && gt(e.ssFallback),
    el: e.el,
    anchor: e.anchor,
    ctx: e.ctx,
    ce: e.ce
  };
  return a && n && on(
    d,
    a.clone(d)
  ), d;
}
function St(e = " ", t = 0) {
  return be(ps, null, e, t);
}
function $e(e = "", t = !1) {
  return t ? (P(), tt(it, null, e)) : be(it, null, e);
}
function Ce(e) {
  return e == null || typeof e == "boolean" ? be(it) : R(e) ? be(
    ee,
    null,
    // #3666, avoid reference pollution when reusing vnode
    e.slice()
  ) : Xr(e) ? Le(e) : be(ps, null, String(e));
}
function Le(e) {
  return e.el === null && e.patchFlag !== -1 || e.memo ? e : gt(e);
}
function an(e, t) {
  let s = 0;
  const { shapeFlag: n } = e;
  if (t == null)
    t = null;
  else if (R(t))
    s = 16;
  else if (typeof t == "object")
    if (n & 65) {
      const r = t.default;
      r && (r._c && (r._d = !1), an(e, r()), r._c && (r._d = !0));
      return;
    } else {
      s = 32;
      const r = t._;
      !r && !Nr(t) ? t._ctx = Ee : r === 3 && Ee && (Ee.slots._ === 1 ? t._ = 1 : (t._ = 2, e.patchFlag |= 1024));
    }
  else M(t) ? (t = { default: t, _ctx: Ee }, s = 32) : (t = String(t), n & 64 ? (s = 16, t = [St(t)]) : s = 8);
  e.children = t, e.shapeFlag |= s;
}
function Jo(...e) {
  const t = {};
  for (let s = 0; s < e.length; s++) {
    const n = e[s];
    for (const r in n)
      if (r === "class")
        t.class !== n.class && (t.class = Ve([t.class, n.class]));
      else if (r === "style")
        t.style = pe([t.style, n.style]);
      else if (os(r)) {
        const i = t[r], o = n[r];
        o && i !== o && !(R(i) && i.includes(o)) && (t[r] = i ? [].concat(i, o) : o);
      } else r !== "" && (t[r] = n[r]);
  }
  return t;
}
function Ae(e, t, s, n = null) {
  Oe(e, t, 7, [
    s,
    n
  ]);
}
const zo = Dr();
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
    propsDefaults: G,
    // inheritAttrs
    inheritAttrs: n.inheritAttrs,
    // state
    ctx: G,
    data: G,
    props: G,
    attrs: G,
    slots: G,
    refs: G,
    setupState: G,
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
  const e = as(), t = (s, n) => {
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
    (s) => Ft = s
  );
}
const Lt = (e) => {
  const t = ce;
  return ns(e), e.scope.on(), () => {
    e.scope.off(), ns(t);
  };
}, On = () => {
  ce && ce.scope.off(), ns(null);
};
function Qr(e) {
  return e.vnode.shapeFlag & 4;
}
let Ft = !1;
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
    Ke();
    const r = e.setupContext = n.length > 1 ? tl(e) : null, i = Lt(e), o = Nt(
      n,
      e,
      0,
      [
        e.props,
        r
      ]
    ), l = zn(o);
    if (Ge(), i(), (l || e.sp) && !Et(e) && Cr(e), l) {
      if (o.then(On, On), t)
        return o.then((a) => {
          Rn(e, a);
        }).catch((a) => {
          fs(a, e, 0);
        });
      e.asyncDep = o;
    } else
      Rn(e, o);
  } else
    ei(e);
}
function Rn(e, t, s) {
  M(t) ? e.type.__ssrInlineRender ? e.ssrRender = t : e.render = t : z(t) && (e.setupState = wr(t)), ei(e);
}
function ei(e, t, s) {
  const n = e.type;
  e.render || (e.render = n.render || Te);
  {
    const r = Lt(e);
    Ke();
    try {
      _o(e);
    } finally {
      Ge(), r();
    }
  }
}
const el = {
  get(e, t) {
    return te(e, "get", ""), e[t];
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
  return e.exposed ? e.exposeProxy || (e.exposeProxy = new Proxy(wr(Ki(e.exposed)), {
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
  return M(e) && "__vccOpts" in e;
}
const nt = (e, t) => Yi(e, t, Ft), nl = "3.5.13";
/**
* @vue/runtime-dom v3.5.13
* (c) 2018-present Yuxi (Evan) You and Vue contributors
* @license MIT
**/
let Ws;
const Mn = typeof window < "u" && window.trustedTypes;
if (Mn)
  try {
    Ws = /* @__PURE__ */ Mn.createPolicy("vue", {
      createHTML: (e) => e
    });
  } catch {
  }
const ti = Ws ? (e) => Ws.createHTML(e) : (e) => e, rl = "http://www.w3.org/2000/svg", il = "http://www.w3.org/1998/Math/MathML", Me = typeof document < "u" ? document : null, Pn = Me && /* @__PURE__ */ Me.createElement("template"), ol = {
  insert: (e, t, s) => {
    t.insertBefore(e, s || null);
  },
  remove: (e) => {
    const t = e.parentNode;
    t && t.removeChild(e);
  },
  createElement: (e, t, s, n) => {
    const r = t === "svg" ? Me.createElementNS(rl, e) : t === "mathml" ? Me.createElementNS(il, e) : s ? Me.createElement(e, { is: s }) : Me.createElement(e);
    return e === "select" && n && n.multiple != null && r.setAttribute("multiple", n.multiple), r;
  },
  createText: (e) => Me.createTextNode(e),
  createComment: (e) => Me.createComment(e),
  setText: (e, t) => {
    e.nodeValue = t;
  },
  setElementText: (e, t) => {
    e.textContent = t;
  },
  parentNode: (e) => e.parentNode,
  nextSibling: (e) => e.nextSibling,
  querySelector: (e) => Me.querySelector(e),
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
      Pn.innerHTML = ti(
        n === "svg" ? `<svg>${e}</svg>` : n === "mathml" ? `<math>${e}</math>` : e
      );
      const l = Pn.content;
      if (n === "svg" || n === "mathml") {
        const a = l.firstChild;
        for (; a.firstChild; )
          l.appendChild(a.firstChild);
        l.removeChild(a);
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
function cl(e, t, s) {
  const n = e[ll];
  n && (t = (t ? [t, ...n] : [...n]).join(" ")), t == null ? e.removeAttribute("class") : s ? e.setAttribute("class", t) : e.className = t;
}
const Dn = Symbol("_vod"), al = Symbol("_vsh"), ul = Symbol(""), fl = /(^|;)\s*display\s*:/;
function dl(e, t, s) {
  const n = e.style, r = Z(s);
  let i = !1;
  if (s && !r) {
    if (t)
      if (Z(t))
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
  Dn in e && (e[Dn] = i ? n.display : "", e[al] && (n.display = "none"));
}
const Fn = /\s*!important$/;
function Xt(e, t, s) {
  if (R(s))
    s.forEach((n) => Xt(e, t, n));
  else if (s == null && (s = ""), t.startsWith("--"))
    e.setProperty(t, s);
  else {
    const n = hl(e, t);
    Fn.test(s) ? e.setProperty(
      ot(n),
      s.replace(Fn, ""),
      "important"
    ) : e[n] = s;
  }
}
const kn = ["Webkit", "Moz", "ms"], $s = {};
function hl(e, t) {
  const s = $s[t];
  if (s)
    return s;
  let n = We(t);
  if (n !== "filter" && n in e)
    return $s[t] = n;
  n = Zn(n);
  for (let r = 0; r < kn.length; r++) {
    const i = kn[r] + n;
    if (i in e)
      return $s[t] = i;
  }
  return t;
}
const Nn = "http://www.w3.org/1999/xlink";
function Ln(e, t, s, n, r, i = Si(t)) {
  n && t.startsWith("xlink:") ? s == null ? e.removeAttributeNS(Nn, t.slice(6, t.length)) : e.setAttributeNS(Nn, t, s) : s == null || i && !er(s) ? e.removeAttribute(t) : e.setAttribute(
    t,
    i ? "" : Ue(s) ? String(s) : s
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
    const l = i === "OPTION" ? e.getAttribute("value") || "" : e.value, a = s == null ? (
      // #11647: value should be set as empty string for null and undefined,
      // but <input type="checkbox"> should be set as 'on'.
      e.type === "checkbox" ? "on" : ""
    ) : String(s);
    (l !== a || !("_value" in e)) && (e.value = a), s == null && e.removeAttribute(t), e._value = s;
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
    const [l, a] = _l(t);
    if (n) {
      const f = i[t] = vl(
        n,
        r
      );
      pl(e, l, f, a);
    } else o && (gl(e, l, o, a), i[t] = void 0);
  }
}
const Bn = /(?:Once|Passive|Capture)$/;
function _l(e) {
  let t;
  if (Bn.test(e)) {
    t = {};
    let n;
    for (; n = e.match(Bn); )
      e = e.slice(0, e.length - n[0].length), t[n[0].toLowerCase()] = !0;
  }
  return [e[2] === ":" ? e.slice(3) : ot(e.slice(2)), t];
}
let Es = 0;
const bl = /* @__PURE__ */ Promise.resolve(), wl = () => Es || (bl.then(() => Es = 0), Es = Date.now());
function vl(e, t) {
  const s = (n) => {
    if (!n._vts)
      n._vts = Date.now();
    else if (n._vts <= s.attached)
      return;
    Oe(
      yl(n, s.value),
      t,
      5,
      [n]
    );
  };
  return s.value = e, s.attached = wl(), s;
}
function yl(e, t) {
  if (R(t)) {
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
e.charCodeAt(2) > 96 && e.charCodeAt(2) < 123, xl = (e, t, s, n, r, i) => {
  const o = r === "svg";
  t === "class" ? cl(e, n, o) : t === "style" ? dl(e, s, n) : os(t) ? qs(t) || ml(e, t, s, n, i) : (t[0] === "." ? (t = t.slice(1), !0) : t[0] === "^" ? (t = t.slice(1), !1) : Sl(e, t, n, o)) ? (Hn(e, t, n), !e.tagName.includes("-") && (t === "value" || t === "checked" || t === "selected") && Ln(e, t, n, o, i, t !== "value")) : /* #11081 force set props for possible async custom element */ e._isVueCE && (/[A-Z]/.test(t) || !Z(n)) ? Hn(e, We(t), n, i, t) : (t === "true-value" ? e._trueValue = n : t === "false-value" && (e._falseValue = n), Ln(e, t, n, o));
};
function Sl(e, t, s, n) {
  if (n)
    return !!(t === "innerHTML" || t === "textContent" || t in e && Wn(t) && M(s));
  if (t === "spellcheck" || t === "draggable" || t === "translate" || t === "form" || t === "list" && e.tagName === "INPUT" || t === "type" && e.tagName === "TEXTAREA")
    return !1;
  if (t === "width" || t === "height") {
    const r = e.tagName;
    if (r === "IMG" || r === "VIDEO" || r === "CANVAS" || r === "SOURCE")
      return !1;
  }
  return Wn(t) && Z(s) ? !1 : t in e;
}
const Al = /* @__PURE__ */ re({ patchProp: xl }, ol);
let Un;
function Il() {
  return Un || (Un = Ro(Al));
}
const Cl = (...e) => {
  const t = Il().createApp(...e), { mount: s } = t;
  return t.mount = (n) => {
    const r = El(n);
    if (!r) return;
    const i = t._component;
    !M(i) && !i.render && !i.template && (i.template = r.innerHTML), r.nodeType === 1 && (r.textContent = "");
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
  return Z(e) ? document.querySelector(e) : e;
}
const Tl = /* @__PURE__ */ new Set();
function Ts(e) {
  return e.executionHost !== null && Tl.has(e.executionHost.trim().toLowerCase());
}
function Ol(e) {
  var t;
  return !!((t = e.executionHost) != null && t.trim());
}
function Rl(e, t, s) {
  return e.logs.filter((n) => {
    if (n.cursor <= s.get(n.runId)) return !1;
    if (t.mode === "all") return !0;
    if (n.runId !== t.runId) return !1;
    const r = e.runs[n.runId];
    return (n.phaseId && (r == null ? void 0 : r.instanceOfPhase[n.phaseId]) || n.instanceId || n.phaseId) === t.instanceId;
  });
}
function Ml(e, t, s) {
  s.set(t, Math.max(s.get(t), e.maxCursor));
}
const Us = "@runner", Vn = 5e3;
function Pl() {
  return { runs: {}, logs: [], seen: {}, maxCursor: 0 };
}
function si(e) {
  return e.outcome !== null || e.abandoned;
}
function Dl(e) {
  return Object.values(e.phases).sort((t, s) => t.order - s.order);
}
function qt(e) {
  e.visible = Dl(e).map((t) => t.instanceId);
}
function Fl(e, t, s) {
  e.visible = e.visible.map((n) => n === t ? s : n);
  for (const n of e.arrows)
    n.from === t && (n.from = s), n.to === t && (n.to = s);
}
const kl = /* @__PURE__ */ new Set([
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
  ), r.outcome = r.outcome ?? n.outcome, r.endedAt = r.endedAt || n.endedAt, r.error = r.error || n.error, r.errorAt = r.errorAt || n.errorAt, delete e.phases[t.phase_id], Fl(e, t.phase_id, s)), e.phases[s] = r, e.instanceOfPhase[t.phase_id] = s, r.phaseId = t.phase_id, r;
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
  if (t.kind === "waiting" ? (r.waitDeadlineAt = t.deadline_at ? Date.parse(t.deadline_at) : null, r.waitReason = t.message, r.lastProgressAt = s) : kl.has(t.kind) && (r.waitDeadlineAt = null, r.waitReason = "", r.lastProgressAt = s), (t.kind === "phase_start" || t.kind === "bound") && !r.started) {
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
  var i, o, l, a;
  const s = t.events.filter((f) => !e.seen[f.event_id]), n = t.runs.some((f) => {
    var p, g, v, E, I, B;
    const d = e.runs[f.run_id];
    return !d || d.status !== f.status || d.endedAt !== f.ended_at || ((p = d.failure) == null ? void 0 : p.detail) !== ((g = f.failure) == null ? void 0 : g.detail) || ((v = d.failure) == null ? void 0 : v.recorded_at) !== ((E = f.failure) == null ? void 0 : E.recorded_at) || ((I = d.failure) == null ? void 0 : I.agent) !== ((B = f.failure) == null ? void 0 : B.agent);
  });
  if (s.length === 0 && !n) return e;
  const r = structuredClone(e);
  for (const f of t.runs) {
    (i = r.runs)[o = f.run_id] ?? (i[o] = Kn(f));
    const d = r.runs[f.run_id];
    d.status = f.status, d.endedAt = f.ended_at, d.failure = f.failure, d.executionHost = f.execution_host ?? d.executionHost;
  }
  for (const f of s.sort((d, p) => d.cursor - p.cursor)) {
    r.seen[f.event_id] = !0, r.maxCursor = Math.max(r.maxCursor, f.cursor), (l = r.runs)[a = f.run_id] ?? (l[a] = Kn({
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
    const a = r.evaluate(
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
    o = a ? "stalled" : e.waitDeadlineAt !== null ? "waiting" : "running", l = [
      Vs(e.startedAt, s),
      (a == null ? void 0 : a.reason) ?? e.waitReason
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
function ec(e, t, s, n, r) {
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
    o.map((g, v) => [g.instanceId, v])
  ), a = Date.parse(e.startedAt) || (((p = e.arrows[0]) == null ? void 0 : p.at) ?? 0), d = e.arrows.filter((g) => l.has(g.from) && l.has(g.to)).sort((g, v) => g.cursor - v.cursor).map((g) => ({
    id: g.id,
    from: l.get(g.from),
    to: l.get(g.to),
    text: g.text,
    dashed: g.dashed,
    failed: g.failed,
    kind: g.kind,
    elapsed: Ql(a, g.at)
  }));
  for (const g of o) {
    if (g.kind === "runner") {
      g.activeFrom = d.length ? 0 : null, g.activeTo = e.status === "running" ? null : d.length - 1;
      continue;
    }
    const v = l.get(g.instanceId), E = d.findIndex((D) => D.to === v || D.from === v), I = d.findIndex(
      (D) => D.kind === "phase_end" && D.from === v
    ), B = e.phases[g.instanceId];
    g.activeFrom = B != null && B.started && E >= 0 ? E : null, g.activeTo = I >= 0 ? I : null;
  }
  return { runId: e.runId, columns: o, rows: d };
}
function tc(e) {
  const t = e.replace(/\.py$/, "").replace(/^adw_/, "").replace(/^(interface|op)_/, "").replace(/_/g, " ").trim();
  return t ? t[0].toUpperCase() + t.slice(1) : "An ADW";
}
function sc(e) {
  if (!e) return "No ADW has run yet -- the next one started will show here";
  const t = tc(e.adwName), s = e.visible.map((f) => e.phases[f]).filter(Boolean), n = s.length, i = s.filter((f) => f.started && !si(f)).at(-1), o = s.find((f) => f.outcome === "fail"), l = (f) => `step ${s.indexOf(f) + 1} of ${n}, ${f.name.replace(/_/g, " ")}`, a = (f) => `${f} step${f === 1 ? "" : "s"}`;
  switch (gs(e) ? "fail" : e.status) {
    case "running":
      return i ? `Running now: ${t} -- ${l(i)}` : n === 0 ? `Running now: ${t} -- starting up` : `Running now: ${t} -- between steps, ${s.filter((f) => f.outcome).length} of ${n} done`;
    case "success":
      return `Finished: ${t} -- all ${a(n)} passed`;
    case "fail":
      return o ? `Failed: ${t} -- stopped at ${l(o)}` : `Failed: ${t} -- after ${a(n)}`;
    case "interrupted":
      return i ? `Stopped: ${t} -- its process ended during ${l(i)}` : `Stopped: ${t} -- its process ended without finishing`;
    default:
      return `${t} -- ${a(n)}`;
  }
}
function nc(e, t, s, n) {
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
    headline: sc(e),
    modeLabel: zl[t],
    filterLabel: s.mode === "all" ? "All events" : `Run ${s.runId} -- phase ${(r == null ? void 0 : r.name) ?? s.instanceId} (${s.instanceId}${r != null && r.attempt ? `, attempt ${r.attempt}` : ""})`,
    clearLabel: e ? `Clear displayed logs for ${e.runId}` : "Clear displayed logs",
    clearDisabledReason: e ? "" : "No ADW run is selected, so there is nothing run-scoped to clear."
  };
}
class rc {
  constructor(t) {
    W(this, "state", Pl());
    W(this, "selected", { runId: null, pinReleased: !1 });
    W(this, "filter", { mode: "all" });
    W(this, "connection", { status: "connecting" });
    W(this, "timeoutSeconds", 120);
    W(this, "lastDelayMs", null);
    W(this, "renderError", "");
    W(this, "dadsComputerOnly", !1);
    W(this, "supervisorEvents", []);
    W(this, "supervisorGaps", []);
    W(this, "supervisorError", "");
    W(this, "supervisorMachine", "");
    W(this, "supervisorAgent", "");
    W(this, "supervisorCorrelate", !1);
    W(this, "unsubscribeSupervisor", null);
    W(this, "tick", null);
    W(this, "unsubscribe", null);
    W(this, "listeners", /* @__PURE__ */ new Set());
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
    this.selected.runId && (Ml(this.state, this.selected.runId, this.deps.cleared), this.publish());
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
      ec(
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
      lines: Rl(this.state, this.filter, this.deps.cleared),
      phaseSelected: this.filter.mode === "phase",
      connection: this.connection,
      renderError: r.error || this.renderError,
      stallTimeoutSeconds: this.timeoutSeconds,
      lastDelayMs: this.lastDelayMs,
      dadsComputerOnly: this.dadsComputerOnly,
      dadsComputerFilterAvailable: i.some(Ol),
      dadsComputerVisibleRuns: o.length,
      supervisor: this.supervisorView((t == null ? void 0 : t.runId) ?? null),
      ...nc(t, s, this.filter, this.state)
    };
  }
  publish() {
    this.deps.legacy.setVisible(this.filter.mode === "all");
    const t = this.view();
    for (const s of this.listeners) s(t);
  }
}
class ic {
  constructor(t) {
    this.runId = t;
  }
  select() {
    return { runId: this.runId, pinReleased: !0 };
  }
  followLive() {
    return this.select();
  }
  mode(t, s) {
    const n = s.find((r) => r.runId === t.runId);
    return n ? n.status === "running" ? "live" : "completed" : "idle";
  }
}
function Os(e) {
  return `${Math.max(0, Math.round(e / 1e3))}s`;
}
class oc {
  evaluate(t, s, n) {
    if (!t.started || t.terminal) return null;
    if (t.waitDeadlineAt !== null) {
      const i = s - t.waitDeadlineAt;
      return i > 0 ? {
        reason: `wait deadline passed ${Os(i)} ago: ${t.waitReason}`
      } : null;
    }
    const r = s - t.lastProgressAt;
    return r > n ? {
      reason: `no progress for ${Os(r)} (timeout ${Os(n)})`
    } : null;
  }
}
class lc {
  async getJSON(t) {
    const s = await fetch(t, { cache: "no-store" });
    if (!s.ok) throw new Error(`HTTP ${s.status} from ${t}`);
    return s.json();
  }
}
class cc {
  set(t, s) {
    return window.setTimeout(t, s);
  }
  clear(t) {
    window.clearTimeout(t);
  }
}
class ac {
  constructor() {
    W(this, "offset", 0);
  }
  align(t) {
    const s = Date.parse(t);
    Number.isNaN(s) || (this.offset = s - Date.now());
  }
  now() {
    return Date.now() + this.offset;
  }
}
class uc {
  setVisible() {
  }
}
class fc {
  get() {
    return 0;
  }
  set() {
  }
}
class dc {
  constructor(t, s, n) {
    W(this, "listeners", /* @__PURE__ */ new Set());
    W(this, "cursor", null);
    W(this, "handle", null);
    W(this, "running", !1);
    W(this, "inflight", !1);
    W(this, "failures", 0);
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
class hc {
  constructor() {
    W(this, "lastGood", { runId: "", columns: [], rows: [] });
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
const pc = { class: "adwdbg-log" }, gc = { class: "adwdbg-log-head" }, mc = { class: "adwdbg-log-label" }, _c = {
  key: 0,
  class: "adwdbg-log-line adwdbg-failure-detail"
}, bc = {
  key: 0,
  class: "adwdbg-log-empty"
}, wc = ["data-kind", "data-run"], vc = /* @__PURE__ */ qe({
  __name: "LogPane",
  props: {
    lines: {},
    label: {},
    tall: { type: Boolean },
    failureDetail: {}
  },
  setup(e) {
    const t = e, s = et(null), n = et(!0);
    function r() {
      const i = s.value;
      i && (n.value = i.scrollHeight - i.scrollTop - i.clientHeight <= 8);
    }
    return zt(() => t.lines.length, async () => {
      n.value && (await yr(), s.value && (s.value.scrollTop = s.value.scrollHeight));
    }, { immediate: !0 }), (i, o) => (P(), j("div", pc, [
      H("div", gc, [
        H("span", mc, J(i.label), 1),
        H("span", null, J(i.lines.length) + " line" + J(i.lines.length === 1 ? "" : "s") + J(n.value ? "" : " · paused (scroll to bottom to follow)"), 1)
      ]),
      i.failureDetail ? (P(), j("div", _c, J(i.failureDetail), 1)) : $e("", !0),
      H("div", {
        ref_key: "host",
        ref: s,
        class: Ve(["adwdbg-log-lines", { "adwdbg-log-tall": i.tall }]),
        role: "log",
        onScroll: r
      }, [
        i.lines.length === 0 ? (P(), j("div", bc, "No ADW events to show.")) : $e("", !0),
        (P(!0), j(ee, null, at(i.lines, (l) => (P(), j("div", {
          key: l.eventId,
          class: "adwdbg-log-line",
          "data-kind": l.kind,
          "data-run": l.runId
        }, J(l.text), 9, wc))), 128))
      ], 34)
    ]));
  }
}), At = 78, yc = 170, kt = 40, fn = 22, Rs = 11;
function Ks(e, t) {
  return (e + 0.5) / Math.max(1, t) * 100;
}
function xc(e) {
  return 100 / Math.max(1, e);
}
function is(e) {
  return fn + e * kt + kt * 0.62;
}
function li(e) {
  return fn * 2 + Math.max(1, e) * kt;
}
function Sc(e, t, s) {
  const n = is(e) - Rs, r = t === null ? li(s) - fn / 2 : is(Math.max(e, t)) + Rs;
  return { top: n, height: Math.max(Rs * 2, r - n) };
}
function Ac(e, t) {
  return e === t ? "self" : e < t ? "right" : "left";
}
const Ic = ["data-status"], Cc = /* @__PURE__ */ qe({
  __name: "ActivationBar",
  props: {
    from: {},
    to: {},
    rows: {},
    status: {}
  },
  setup(e) {
    const t = e, s = nt(() => Sc(t.from, t.to, t.rows));
    return (n, r) => (P(), j("span", {
      class: Ve(["sd-bar", { "sd-bar-open": n.to === null }]),
      "data-status": n.status,
      style: pe({ top: `${s.value.top}px`, height: `${s.value.height}px` })
    }, null, 14, Ic));
  }
}), $c = ["data-lifeline"], Ec = /* @__PURE__ */ qe({
  __name: "Lifeline",
  props: {
    column: {},
    centre: {},
    rows: {}
  },
  setup(e) {
    return (t, s) => (P(), j("div", {
      class: "sd-lifeline-track",
      "data-lifeline": t.column.instanceId,
      style: pe({ left: `${t.centre}%` })
    }, [
      s[0] || (s[0] = H("span", { class: "sd-lifeline" }, null, -1)),
      t.column.activeFrom !== null && t.column.activeFrom !== void 0 ? (P(), tt(Cc, {
        key: 0,
        from: t.column.activeFrom,
        to: t.column.activeTo ?? null,
        rows: t.rows,
        status: t.column.status
      }, null, 8, ["from", "to", "rows", "status"])) : $e("", !0)
    ], 12, $c));
  }
}), Tc = ["data-kind", "data-status", "data-row"], Oc = ["title"], Rc = {
  key: 1,
  class: "sd-label-text"
}, Mc = /* @__PURE__ */ qe({
  __name: "MessageArrow",
  props: {
    row: {},
    index: {},
    count: {}
  },
  emits: ["select"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = nt(() => Ac(s.row.from, s.row.to)), i = nt(() => {
      const o = `${is(s.index) - kt * 0.62}px`, l = `${kt}px`, a = Ks(s.row.from, s.count);
      if (r.value === "self") {
        const d = s.row.from === s.count - 1 ? 0.46 : 0.92;
        return { top: o, height: l, left: `${a}%`, width: `${xc(s.count) * d}%` };
      }
      const f = Ks(s.row.to, s.count);
      return { top: o, height: l, left: `${Math.min(a, f)}%`, width: `${Math.abs(f - a)}%` };
    });
    return (o, l) => (P(), j("div", {
      class: Ve(["sd-message", [`sd-${r.value}`, { "sd-dashed": o.row.dashed }]]),
      "data-kind": o.row.kind,
      "data-status": o.row.failed ? "fail" : void 0,
      "data-row": o.index,
      style: pe(i.value)
    }, [
      H("div", {
        class: "sd-label",
        title: o.row.text
      }, [
        o.row.failed ? (P(), j("button", {
          key: 0,
          class: "sd-label-text sd-failed-arrow",
          type: "button",
          onClick: l[0] || (l[0] = (a) => n("select"))
        }, J(o.row.text), 1)) : (P(), j("span", Rc, J(o.row.text), 1))
      ], 8, Oc),
      H("div", {
        class: "sd-line",
        "aria-hidden": "true",
        onClick: l[1] || (l[1] = (a) => o.row.failed && n("select"))
      }, l[2] || (l[2] = [
        H("span", { class: "sd-head" }, null, -1)
      ]))
    ], 14, Tc));
  }
}), Pc = ["data-status", "data-instance", "data-edge", "data-participant", "title", "aria-pressed"], Dc = { class: "sd-name" }, Fc = { class: "sd-status" }, Gn = /* @__PURE__ */ qe({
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
    return (i, o) => (P(), j("button", {
      type: "button",
      class: Ve(["sd-box", { "sd-selected": i.column.selected, "sd-runner": i.column.kind === "runner" }]),
      "data-status": i.column.status,
      "data-instance": i.column.instanceId,
      "data-edge": i.edge,
      "data-participant": i.column.kind ?? "phase",
      title: r(),
      "aria-pressed": i.column.selected,
      onClick: o[0] || (o[0] = (l) => n("select", i.column))
    }, [
      H("span", Dc, [
        St(J(i.column.name), 1),
        i.column.attempt && i.column.attempt > 1 ? (P(), j(ee, { key: 0 }, [
          St(" · attempt " + J(i.column.attempt), 1)
        ], 64)) : $e("", !0)
      ]),
      H("span", Fc, [
        St(J(i.column.statusLabel), 1),
        i.column.detail ? (P(), j(ee, { key: 0 }, [
          St(" · " + J(i.column.detail), 1)
        ], 64)) : $e("", !0)
      ])
    ], 10, Pc));
  }
}), kc = /* @__PURE__ */ qe({
  __name: "TimeAxis",
  props: {
    rows: {}
  },
  setup(e) {
    return (t, s) => (P(), j("div", {
      class: "sd-axis",
      style: pe({ width: `${He(At)}px` }),
      "aria-hidden": "true"
    }, [
      (P(!0), j(ee, null, at(t.rows, (n, r) => (P(), j("span", {
        key: n.id,
        class: "sd-tick",
        style: pe({ top: `${He(is)(r)}px` })
      }, J(n.elapsed), 5))), 128))
    ], 4));
  }
}), Nc = { class: "sd" }, Lc = { class: "sd-tools" }, Hc = { class: "sd-zoom-value" }, jc = { class: "sd-hint" }, Bc = { class: "sd-frozen" }, Wc = /* @__PURE__ */ qe({
  __name: "SequenceDiagram",
  props: {
    model: {},
    hint: { default: "Click a phase box to filter the events below; click the ADW box for all events." }
  },
  emits: ["phase-click", "runner-click"],
  setup(e, { emit: t }) {
    const s = e, n = t, r = et(1), i = et(null), o = et(null), l = et(!1);
    let a = null;
    Tr(() => {
      typeof IntersectionObserver > "u" || !i.value || !o.value || (a = new IntersectionObserver(([v]) => {
        l.value = v.isIntersecting;
      }, { root: i.value }), a.observe(o.value));
    }), ln(() => a == null ? void 0 : a.disconnect());
    const f = nt(() => Math.max(1, s.model.columns.length)), d = nt(() => s.model.rows.length), p = nt(() => `${At + f.value * yc}px`);
    function g(v) {
      v.kind === "runner" ? n("runner-click") : n("phase-click", v.instanceId);
    }
    return (v, E) => (P(), j("div", Nc, [
      H("div", Lc, [
        H("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom out",
          onClick: E[0] || (E[0] = (I) => r.value = Math.max(0.4, r.value - 0.1))
        }, "-"),
        H("span", Hc, J(Math.round(r.value * 100)) + "%", 1),
        H("button", {
          type: "button",
          class: "sd-zoom",
          "aria-label": "Zoom in",
          onClick: E[1] || (E[1] = (I) => r.value = Math.min(2, r.value + 0.1))
        }, "+"),
        H("button", {
          type: "button",
          class: "sd-zoom",
          onClick: E[2] || (E[2] = (I) => r.value = 1)
        }, "Reset"),
        H("span", jc, J(v.hint), 1)
      ]),
      H("div", {
        ref_key: "scroller",
        ref: i,
        class: "sd-scroll"
      }, [
        H("div", {
          class: "sd-canvas",
          style: pe({ zoom: r.value, minWidth: p.value })
        }, [
          H("div", Bc, [
            H("div", {
              class: Ve(["sd-titles sd-titles-top", { "sd-pinned": !l.value }]),
              style: pe({ paddingLeft: `${He(At)}px` })
            }, [
              (P(!0), j(ee, null, at(v.model.columns, (I) => (P(), tt(Gn, {
                key: I.instanceId,
                column: I,
                edge: "top",
                onSelect: g
              }, null, 8, ["column"]))), 128))
            ], 6),
            H("div", {
              class: "sd-body",
              style: pe({ height: `${He(li)(d.value)}px` })
            }, [
              be(kc, {
                rows: v.model.rows
              }, null, 8, ["rows"]),
              H("div", {
                class: "sd-plot",
                style: pe({ left: `${He(At)}px` })
              }, [
                (P(!0), j(ee, null, at(v.model.columns, (I, B) => (P(), tt(Ec, {
                  key: I.instanceId,
                  column: I,
                  centre: He(Ks)(B, f.value),
                  rows: d.value
                }, null, 8, ["column", "centre", "rows"]))), 128)),
                (P(!0), j(ee, null, at(v.model.rows, (I, B) => (P(), tt(Mc, {
                  key: I.id,
                  row: I,
                  index: B,
                  count: f.value,
                  onSelect: (D) => g(v.model.columns[I.from])
                }, null, 8, ["row", "index", "count", "onSelect"]))), 128))
              ], 4)
            ], 4)
          ]),
          H("div", {
            ref_key: "bottomRow",
            ref: o,
            class: "sd-titles sd-titles-bottom",
            style: pe({ marginLeft: `${He(At)}px` })
          }, [
            (P(!0), j(ee, null, at(v.model.columns, (I) => (P(), tt(Gn, {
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
}), Uc = {
  key: 0,
  class: "adwseq",
  "aria-label": "ADW run sequence diagram"
}, Vc = { class: "adwseq-head" }, Kc = { "data-field": "headline" }, Gc = ["data-run-status"], qc = {
  key: 0,
  class: "adwdbg-warn",
  "data-warning": "connection",
  role: "status"
}, Jc = {
  key: 1,
  class: "adwdbg-warn",
  "data-warning": "feed",
  role: "status"
}, zc = {
  key: 2,
  class: "adwdbg-warn",
  "data-warning": "render",
  role: "alert"
}, Yc = { class: "adwseq-stage" }, Xc = {
  key: 1,
  class: "adwdbg-idle",
  "data-field": "idle"
}, Zc = ["aria-label"], qn = "@all", Qc = /* @__PURE__ */ qe({
  __name: "RunSequencePanel",
  props: {
    controller: {}
  },
  setup(e) {
    const t = e, s = Gi(null), n = et(null), r = t.controller.subscribe((l) => {
      s.value = l;
    });
    ln(r), Rr((l) => (t.controller.reportRenderError(l instanceof Error ? l.message : String(l)), !1));
    function i(l) {
      if (n.value === l) {
        n.value = null, t.controller.allEvents();
        return;
      }
      n.value = l, l === qn ? t.controller.allEvents() : t.controller.selectPhase(l);
    }
    function o() {
      n.value && i(n.value);
    }
    return (l, a) => s.value ? (P(), j("section", Uc, [
      H("header", Vc, [
        H("strong", Kc, J(s.value.headline), 1),
        s.value.runStatus ? (P(), j("span", {
          key: 0,
          class: "adwdbg-chip",
          "data-run-status": s.value.runStatus,
          "data-field": "status"
        }, J(s.value.runStatus), 9, Gc)) : $e("", !0)
      ]),
      s.value.connection.status === "disconnected" ? (P(), j("p", qc, " Event feed disconnected (attempt " + J(s.value.connection.attempts) + "): " + J(s.value.connection.reason) + ". Showing the last events received. ", 1)) : s.value.connection.status === "degraded" ? (P(), j("p", Jc, " The ADW trace cannot be read: " + J(s.value.connection.reason), 1)) : $e("", !0),
      s.value.renderError ? (P(), j("p", zc, " Diagram could not be redrawn (" + J(s.value.renderError) + "). Showing the last good diagram. ", 1)) : $e("", !0),
      H("div", Yc, [
        s.value.diagram.columns.length ? (P(), tt(Wc, {
          key: 0,
          model: s.value.diagram,
          hint: "Click a phase to open its console; click it again to close.",
          onPhaseClick: a[0] || (a[0] = (f) => i(f)),
          onRunnerClick: a[1] || (a[1] = (f) => i(qn))
        }, null, 8, ["model"])) : (P(), j("p", Xc, J(s.value.connection.status === "connecting" ? "Loading the run…" : "This run has not started a step yet."), 1)),
        n.value ? (P(), j("div", {
          key: 2,
          class: "adwseq-popup",
          "data-field": "popup",
          role: "dialog",
          "aria-label": s.value.filterLabel
        }, [
          H("button", {
            type: "button",
            class: "adwseq-close",
            "aria-label": "Close console",
            onClick: a[2] || (a[2] = (f) => o())
          }, "×"),
          be(vc, {
            lines: s.value.lines,
            label: s.value.filterLabel,
            "failure-detail": s.value.failureDetail,
            tall: !1
          }, null, 8, ["lines", "label", "failure-detail"])
        ], 8, Zc)) : $e("", !0)
      ])
    ])) : $e("", !0);
  }
});
function sa(e, t) {
  const s = new cc();
  let n = !0;
  const r = new rc({
    source: new dc(new lc(), s, {
      url: t.url,
      activeMs: 1500,
      idleMs: 15e3,
      retryStepMs: 2e3,
      retryMaxMs: 15e3,
      isActive: () => n && document.visibilityState !== "hidden"
    }),
    selection: new ic(t.runId),
    stall: new oc(),
    renderer: new hc(),
    cleared: new fc(),
    legacy: new uc(),
    clock: new ac(),
    timer: s
  }), i = r.subscribe((l) => {
    n = l.runStatus === "running" || l.runStatus === null;
  }), o = Cl(Qc, { controller: r });
  return o.mount(e), r.start(), {
    controller: r,
    unmount() {
      i(), r.dispose(), o.unmount();
    }
  };
}
export {
  sa as mountRunSequence
};
