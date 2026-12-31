/* jrt.h - just enough of Java for the C++ that tools/java2cpp.py makes from Scene3D.java, so the 3D scene has one source on every platform.
 * Fire Emblem Dual 3DS's, with HashMap.values() and Arrays.equals added for Fusion Dual's scene.
 * Arrays and objects are counted references, as they are references in Java. Not thread-safe: one thread owns a scene. */
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <initializer_list>
#include <type_traits>
#include <utility>
#include <vector>
#include <algorithm>
#include <cstddef>

typedef int8_t jbyte;
typedef int64_t jlong;

/* Java's >>>, by the left side's type */
static inline int ushr(int a, int n) { return (int)((unsigned)a >> (n & 31)); }
static inline jlong ushr(jlong a, int n) { return (jlong)((uint64_t)a >> (n & 63)); }

#ifdef JRT_CHECK
#include <stdio.h>
#define JRT_BOUNDS(i, n) do { if ((unsigned)(i) >= (unsigned)(n)) { fprintf(stderr, "index %d of %d at %s:%d\n", (int)(i), (int)(n), __FILE__, __LINE__); abort(); } } while (0)
#else
#define JRT_BOUNDS(i, n) ((void)0)
#endif

template <class T> struct ArrBody { int refs; int length; bool own; T *data; };

template <class T> struct Arr {
    ArrBody<T> *p;
    Arr() : p(nullptr) {}
    Arr(std::nullptr_t) : p(nullptr) {}
    explicit Arr(int n) { init(n); }
    Arr(std::initializer_list<T> l) { init((int)l.size()); int i = 0; for (const T &v : l) p->data[i++] = v; }
    Arr(const Arr &o) : p(o.p) { if (p) p->refs++; }
    Arr(Arr &&o) noexcept : p(o.p) { o.p = nullptr; }
    ~Arr() { drop(); }
    Arr &operator=(const Arr &o) { if (o.p) o.p->refs++; drop(); p = o.p; return *this; }
    Arr &operator=(Arr &&o) noexcept { if (this != &o) { drop(); p = o.p; o.p = nullptr; } return *this; }
    Arr &operator=(std::nullptr_t) { drop(); p = nullptr; return *this; }
    /* memory someone else owns: the snapshot, the ROM */
    static Arr wrap(T *data, int n) { Arr a; a.p = new ArrBody<T>{1, n, false, data}; return a; }
    /* one-off: a[n][m], every row its own */
    template <class R = T> static Arr make2(int n, int m) { Arr a(n); for (int i = 0; i < n; i++) a.p->data[i] = R(m); return a; }
    inline T &operator[](int i) const { JRT_BOUNDS(i, p->length); return p->data[i]; }
    ArrBody<T> *operator->() const { return p; }
    bool operator==(std::nullptr_t) const { return !p; }
    bool operator!=(std::nullptr_t) const { return p != nullptr; }
    bool operator==(const Arr &o) const { return p == o.p; }
    bool operator!=(const Arr &o) const { return p != o.p; }
    T *begin() const { return p->data; }
    T *end() const { return p->data + p->length; }
private:
    void init(int n) {
        p = new ArrBody<T>{1, n, true, nullptr};
        if (std::is_trivial<T>::value) p->data = (T *)calloc(n ? n : 1, sizeof(T));
        else p->data = new T[n ? n : 1]();
    }
    void drop() {
        if (!p || --p->refs) return;
        if (p->own) { if (std::is_trivial<T>::value) free((void *)p->data); else delete[] p->data; }
        delete p;
    }
};

/* a reference to an object */
template <class T> struct Ref {
    struct Box { int refs; T v; template <class... A> Box(A &&...a) : refs(1), v(std::forward<A>(a)...) {} };
    Box *b;
    Ref() : b(nullptr) {}
    Ref(std::nullptr_t) : b(nullptr) {}
    Ref(Box *x) : b(x) {}
    Ref(const Ref &o) : b(o.b) { if (b) b->refs++; }
    Ref(Ref &&o) noexcept : b(o.b) { o.b = nullptr; }
    ~Ref() { if (b && !--b->refs) delete b; }
    Ref &operator=(const Ref &o) { if (o.b) o.b->refs++; if (b && !--b->refs) delete b; b = o.b; return *this; }
    Ref &operator=(std::nullptr_t) { if (b && !--b->refs) delete b; b = nullptr; return *this; }
    T *operator->() const { return &b->v; }
    bool operator==(std::nullptr_t) const { return !b; }
    bool operator!=(std::nullptr_t) const { return b != nullptr; }
    bool operator==(const Ref &o) const { return b == o.b; }
    bool operator!=(const Ref &o) const { return b != o.b; }
};
template <class T, class... A> Ref<T> mk(A &&...a) { return Ref<T>(new typename Ref<T>::Box(std::forward<A>(a)...)); }

/* a boxed int: a map's value can be null */
struct Integer {
    int v; bool has;
    Integer() : v(0), has(false) {}
    Integer(int x) : v(x), has(true) {}
    Integer(std::nullptr_t) : v(0), has(false) {}
    operator int() const { return v; }
    Integer &operator+=(int x) { v += x; return *this; }
    bool operator==(std::nullptr_t) const { return !has; }
    bool operator!=(std::nullptr_t) const { return has; }
    static const int MAX_VALUE = 2147483647, MIN_VALUE = -2147483647 - 1;
};

/* ArrayList */
template <class T> struct ListBody {
    std::vector<T> v;
    void add(const T &x) { v.push_back(x); }
    T get(int i) const { JRT_BOUNDS(i, v.size()); return v[i]; }
    int size() const { return (int)v.size(); }
    bool isEmpty() const { return v.empty(); }
    void clear() { v.clear(); }
    void set(int i, const T &x) { v[i] = x; }
    void remove(int i) { v.erase(v.begin() + i); }
    template <class C> void sortBy(C cmp) { std::stable_sort(v.begin(), v.end(), [&](const T &a, const T &b) { return cmp(a, b) < 0; }); }
};
template <class T> struct ArrayList {
    Ref<ListBody<T>> r;
    ArrayList() {}
    ArrayList(std::nullptr_t) {}
    static ArrayList mk_() { ArrayList a; a.r = mk<ListBody<T>>(); return a; }
    ListBody<T> *operator->() const { return r.operator->(); }
    auto begin() const { return r->v.begin(); }
    auto end() const { return r->v.end(); }
    bool operator==(std::nullptr_t) const { return r == nullptr; }
    bool operator!=(std::nullptr_t) const { return r != nullptr; }
};

/* HashMap and HashSet, of int keys. Open addressing, in insertion order for walking: Scene3D never depends on the order (tests/viewer/parity.js has JS's Map, in insertion order, against Java's HashMap) */
struct IntIndex {
    std::vector<int> slot;      /* 0 empty, else index + 1 */
    int mask = 0;
    void rehash(const std::vector<int> &keys) {
        int cap = 16; while (cap < (int)keys.size() * 2 + 2) cap <<= 1;
        slot.assign(cap, 0); mask = cap - 1;
        for (int i = 0; i < (int)keys.size(); i++) { unsigned h = hashOf(keys[i]) & mask; while (slot[h]) h = (h + 1) & mask; slot[h] = i + 1; }
    }
    static unsigned hashOf(int k) { unsigned x = (unsigned)k * 2654435769u; return x ^ (x >> 15); }
    int find(int k, const std::vector<int> &keys) const {
        if (slot.empty()) return -1;
        unsigned h = hashOf(k) & mask;
        while (slot[h]) { int i = slot[h] - 1; if (keys[i] == k) return i; h = (h + 1) & mask; }
        return -1;
    }
};
template <class V> struct MapEntry {
    int k; V val;
    int getKey() const { return k; }
    V getValue() const { return val; }
    const MapEntry *operator->() const { return this; }
};
template <class V> struct MapBody {
    std::vector<int> keys; std::vector<V> vals; IntIndex ix;
    V get(int k) const { int i = ix.find(k, keys); return i < 0 ? V() : vals[i]; }
    bool containsKey(int k) const { return ix.find(k, keys) >= 0; }
    void put(int k, const V &v) {
        int i = ix.find(k, keys);
        if (i >= 0) { vals[i] = v; return; }
        keys.push_back(k); vals.push_back(v);
        if ((int)ix.slot.size() < (int)keys.size() * 2) ix.rehash(keys);
        else { unsigned h = IntIndex::hashOf(k) & ix.mask; while (ix.slot[h]) h = (h + 1) & ix.mask; ix.slot[h] = (int)keys.size(); }
    }
    void remove(int k) { int i = ix.find(k, keys); if (i < 0) return; keys.erase(keys.begin() + i); vals.erase(vals.begin() + i); ix.rehash(keys); }
    int size() const { return (int)keys.size(); }
    bool isEmpty() const { return keys.empty(); }
    void clear() { keys.clear(); vals.clear(); ix.slot.clear(); ix.mask = 0; }
    std::vector<V> values() const { return vals; }                       /* a copy: walking it while removing is safe */
    std::vector<MapEntry<V>> entrySet() const { std::vector<MapEntry<V>> o; o.reserve(keys.size()); for (size_t i = 0; i < keys.size(); i++) o.push_back(MapEntry<V>{keys[i], vals[i]}); return o; }
};
template <class K, class V> struct HashMap {
    Ref<MapBody<V>> r;
    HashMap() {}
    HashMap(std::nullptr_t) {}
    static HashMap mk_() { HashMap a; a.r = mk<MapBody<V>>(); return a; }
    MapBody<V> *operator->() const { return r.operator->(); }
    bool operator==(std::nullptr_t) const { return r == nullptr; }
    bool operator!=(std::nullptr_t) const { return r != nullptr; }
};
struct SetBody {
    std::vector<int> keys; IntIndex ix;
    bool contains(int k) const { return ix.find(k, keys) >= 0; }
    bool add(int k) {
        if (contains(k)) return false;
        keys.push_back(k);
        if ((int)ix.slot.size() < (int)keys.size() * 2) ix.rehash(keys);
        else { unsigned h = IntIndex::hashOf(k) & ix.mask; while (ix.slot[h]) h = (h + 1) & ix.mask; ix.slot[h] = (int)keys.size(); }
        return true;
    }
    template <class S> void addAll(const S &o) { for (int k : o) add(k); }
    template <class S> void removeAll(const S &o) { for (int k : o) remove(k); }
    void remove(int k) { if (!contains(k)) return; std::vector<int> n; for (int x : keys) if (x != k) n.push_back(x); keys.swap(n); ix.rehash(keys); }
    int size() const { return (int)keys.size(); }
    bool isEmpty() const { return keys.empty(); }
    void clear() { keys.clear(); ix.slot.clear(); ix.mask = 0; }
};
template <class K> struct HashSet {
    Ref<SetBody> r;
    HashSet() {}
    HashSet(std::nullptr_t) {}
    static HashSet mk_() { HashSet a; a.r = mk<SetBody>(); return a; }
    SetBody *operator->() const { return r.operator->(); }
    auto begin() const { return r->keys.begin(); }
    auto end() const { return r->keys.end(); }
    bool operator==(std::nullptr_t) const { return r == nullptr; }
    bool operator!=(std::nullptr_t) const { return r != nullptr; }
};

/* java.lang.Math */
struct Math {
    static constexpr double PI = 3.141592653589793;
    template <class A, class B> static inline typename std::common_type<A, B>::type max(A a, B b) { typedef typename std::common_type<A, B>::type C; return (C)a > (C)b ? (C)a : (C)b; }
    template <class A, class B> static inline typename std::common_type<A, B>::type min(A a, B b) { typedef typename std::common_type<A, B>::type C; return (C)a < (C)b ? (C)a : (C)b; }
    static inline int abs(int a) { return a < 0 ? -a : a; }
    static inline jlong abs(jlong a) { return a < 0 ? -a : a; }
    static inline float abs(float a) { return fabsf(a); }
    static inline double abs(double a) { return fabs(a); }
    static inline double floor(double a) { return ::floor(a); }
    static inline double ceil(double a) { return ::ceil(a); }
    static inline double sqrt(double a) { return ::sqrt(a); }
    static inline double sin(double a) { return ::sin(a); }
    static inline double cos(double a) { return ::cos(a); }
    static inline double tan(double a) { return ::tan(a); }
    static inline double atan(double a) { return ::atan(a); }
    static inline double atan2(double a, double b) { return ::atan2(a, b); }
    static inline double hypot(double a, double b) { return ::hypot(a, b); }
    static inline double exp(double a) { return ::exp(a); }
    static inline double pow(double a, double b) { return ::pow(a, b); }
    static inline double toRadians(double a) { return a * PI / 180; }
    static inline int round(float a) { return (int)::floor(a + 0.5f); }
    static inline jlong round(double a) { return (jlong)::floor(a + 0.5); }
};
/* % on floating point, as Java has it */
static inline double jmod(double a, double b) { return fmod(a, b); }
static inline float jmod(float a, float b) { return fmodf(a, b); }

struct Arrays {
    template <class T, class V> static void fill(const Arr<T> &a, V v) { for (int i = 0; i < a->length; i++) a.p->data[i] = (T)v; }
    template <class T, class V> static void fill(const Arr<T> &a, int from, int to, V v) { for (int i = from; i < to; i++) a.p->data[i] = (T)v; }
    template <class T> static Arr<T> copyOf(const Arr<T> &a, int n) { Arr<T> o(n); int m = a->length < n ? a->length : n; for (int i = 0; i < m; i++) o.p->data[i] = a.p->data[i]; return o; }
    template <class T> static Arr<T> copyOfRange(const Arr<T> &a, int from, int to) { Arr<T> o(to - from); int m = a->length < to ? a->length : to; for (int i = from; i < m; i++) o.p->data[i - from] = a.p->data[i]; return o; }
    template <class T> static bool equals(const Arr<T> &a, const Arr<T> &b) {
        if (a.p == b.p) return true;
        if (!a.p || !b.p || a->length != b->length) return false;
        return !memcmp(a.p->data, b.p->data, (size_t)a->length * sizeof(T));
    }
    template <class T> static void sort(const Arr<T> &a) { std::sort(a.begin(), a.end()); }
    template <class T> static void sort(const Arr<T> &a, int from, int to) { std::sort(a.begin() + from, a.begin() + to); }
};
struct System {
    template <class T> static inline void arraycopy(const Arr<T> &a, int i, const Arr<T> &b, int j, int n) {
        if (std::is_trivial<T>::value) memmove(b.p->data + j, a.p->data + i, n * sizeof(T));
        else if (&a.p->data[i] < &b.p->data[j]) for (int k = n - 1; k >= 0; k--) b.p->data[j + k] = a.p->data[i + k];
        else for (int k = 0; k < n; k++) b.p->data[j + k] = a.p->data[i + k];
    }
};
