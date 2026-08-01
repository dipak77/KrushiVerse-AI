
        const { useState, useEffect, useRef } = React;
        // ─── P0 auth: only real Firebase sessions count on production hosts ───
        const IS_LOCAL = window.location.hostname === 'localhost' ||
                         window.location.hostname === '127.0.0.1' ||
                         window.location.hostname.startsWith('192.168.') ||
                         window.location.hostname.startsWith('10.') ||
                         window.location.hostname.endsWith('.local');
        const URL_PARAMS = new URLSearchParams(window.location.search);
        // Explicit opt-in local UI demo only (never pretends to be Google-verified)
        const LOCAL_DEMO_UI = IS_LOCAL && (URL_PARAMS.get("demo") === "1" || URL_PARAMS.get("demo") === "true");

        const API_BASE = "";

        // Firebase Auth Config Fallback & Helpers
        const firebaseConfig = {
            authDomain: "aikrushimitrav1.firebaseapp.com",
            projectId: "aikrushimitrav1",
            storageBucket: "aikrushimitrav1.appspot.com"
        };
        // P1-4 App Check: enable via window config or query (must match Node ENABLE_APP_CHECK)
        // window.__KRUSHI_ENABLE_APPCHECK__ = true;
        // window.__RECAPTCHA_SITE_KEY__ = "6L...";
        const RECAPTCHA_SITE_KEY = (typeof window !== "undefined" && window.__RECAPTCHA_SITE_KEY__) ||
            URL_PARAMS.get("recaptcha_site_key") || "";
        const ENABLE_RECAPTCHA =
            (typeof window !== "undefined" && window.__KRUSHI_ENABLE_APPCHECK__ === true) ||
            URL_PARAMS.get("appcheck") === "1" ||
            (window.location.hostname.endsWith("aikrushimitra.in") &&
                window.__KRUSHI_ENABLE_APPCHECK__ !== false &&
                !!RECAPTCHA_SITE_KEY);

        if (window.firebase) {
            if (!firebase.apps.length) {
                try { firebase.initializeApp(firebaseConfig); } catch(e){}
            }
            try {
                if (ENABLE_RECAPTCHA && firebase.appCheck && RECAPTCHA_SITE_KEY) {
                    const appCheck = firebase.appCheck();
                    // Prefer Enterprise if available; fall back to standard provider name if present
                    const Provider = firebase.appCheck.ReCaptchaEnterpriseProvider ||
                        firebase.appCheck.ReCaptchaV3Provider;
                    if (Provider) {
                        appCheck.activate(new Provider(RECAPTCHA_SITE_KEY), true);
                        console.info("Firebase App Check activated");
                    } else {
                        console.warn("App Check provider unavailable in this SDK build");
                    }
                } else if (window.location.hostname.endsWith("aikrushimitra.in") && !RECAPTCHA_SITE_KEY) {
                    console.warn("App Check not configured: set window.__RECAPTCHA_SITE_KEY__");
                }
            } catch(e) {
                console.warn("App Check initialization error:", e);
            }
        }

        function getFirebaseUser() {
            try {
                if (window.firebase && firebase.auth && firebase.auth().currentUser) {
                    return firebase.auth().currentUser;
                }
            } catch (e) {}
            return null;
        }

        function userFromFirebase(u) {
            if (!u) return null;
            return {
                uid: u.uid,
                displayName: u.displayName || "शेतकरी मित्र",
                email: u.email || "",
                photoURL: u.photoURL || "",
                provider: "Google",
                isDemo: false,
                verified: true
            };
        }

        /** Reject legacy fake localStorage identities (P0-1) */
        function sanitizeCachedUser(raw) {
            if (!raw || typeof raw !== "object") return null;
            if (raw.isDemo || raw.provider === "local-demo") {
                return LOCAL_DEMO_UI ? raw : null;
            }
            // Old fake UIDs that never came from Firebase
            const uid = String(raw.uid || "");
            if (
                uid === "google_user_9832749812" ||
                uid.startsWith("google_user_mobile_") ||
                uid.startsWith("google_user_fallback_") ||
                uid.startsWith("local_demo_")
            ) {
                return null;
            }
            // Cache is display-only until onAuthStateChanged confirms Firebase session
            return { ...raw, verified: false, isDemo: false };
        }

        async function getAuthHeaders() {
            const headers = {};
            const fu = getFirebaseUser();
            if (fu) {
                try {
                    const token = await fu.getIdToken(false);
                    if (token) headers["Authorization"] = "Bearer " + token;
                } catch(e) {
                    console.warn("Failed to fetch ID token:", e);
                }
            }
            try {
                if (ENABLE_RECAPTCHA && window.firebase && firebase.appCheck && typeof firebase.appCheck === 'function') {
                    const appCheckInstance = firebase.appCheck();
                    if (appCheckInstance && typeof appCheckInstance.getToken === 'function') {
                        const appCheckTokenResult = await appCheckInstance.getToken(false);
                        if (appCheckTokenResult && appCheckTokenResult.token) {
                            headers["X-Firebase-AppCheck"] = appCheckTokenResult.token;
                        }
                    }
                }
            } catch(e) {
                console.warn("App Check token omitted:", e);
            }
            return headers;
        }

        async function loginWithGoogle() {
            // P0-1: never invent a "Google" user. Local demo is explicit and labeled.
            if (LOCAL_DEMO_UI) {
                const demoUser = {
                    uid: "local_demo_ui_only",
                    displayName: "Local Demo (UI only)",
                    email: "",
                    photoURL: "",
                    provider: "local-demo",
                    isDemo: true,
                    verified: false
                };
                localStorage.setItem("krushi_user", JSON.stringify(demoUser));
                window.location.reload();
                return demoUser;
            }

            if (!window.firebase || !firebase.auth) {
                alert("Firebase Auth उपलब्ध नाही. कृपया नेटवर्क तपासा किंवा नंतर पुन्हा प्रयत्न करा.\n\nFirebase Auth is unavailable. Please try again.");
                return null;
            }

            const provider = new firebase.auth.GoogleAuthProvider();
            provider.addScope('profile');
            provider.addScope('email');

            const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);

            try {
                if (isMobile) {
                    try {
                        const res = await firebase.auth().signInWithPopup(provider);
                        return res.user;
                    } catch(popupErr) {
                        // Prefer redirect over inventing a user
                        await firebase.auth().signInWithRedirect(provider);
                        return null;
                    }
                } else {
                    const res = await firebase.auth().signInWithPopup(provider);
                    return res.user;
                }
            } catch(err) {
                console.warn("Google Auth failed:", err);
                alert("Google लॉगिन अयशस्वी: " + (err?.message || err) + "\n\nकृपया पुन्हा प्रयत्न करा. (No fake login is created.)");
                return null;
            }
        }

        async function logoutGoogle() {
            localStorage.removeItem("krushi_user");
            if (window.firebase && firebase.auth) {
                try { await firebase.auth().signOut(); } catch(e){}
            }
            window.location.reload();
        }

        /** Display label for answer source (P0-3) */
        function formatSourceLabel(meta) {
            if (!meta) return "AI Krushi Mitra";
            if (meta.neural === false || meta.model_name === "node-fast-path" || meta.source === "node_gateway_fast_path") {
                const mode = meta.mode || "fast-path";
                const ms = meta.latency_ms != null ? meta.latency_ms + "ms" : "";
                return "⚡ Edge cache · " + mode + (ms ? " · " + ms : "");
            }
            const name = meta.model_name || meta.model_variant || "neural";
            const ms = meta.latency_ms != null ? meta.latency_ms + "ms" : "";
            return "🧠 " + name + (ms ? " · " + ms : "");
        }

        function getSmartFollowUps(p) {
            const crop = (p?.meta?.crop || "").toLowerCase();
            const intent = (p?.meta?.intent || "").toLowerCase();

            if (crop.includes("कापूस") || crop.includes("cotton")) {
                return [
                    { icon: "🐛", text: "कापूस बोंड अळीसाठी निंबोळी अर्क ५% कसा बनवावा?", query: "कापूस बोंड अळीसाठी निंबोळी अर्क ५% कसा बनवावा?" },
                    { icon: "🧪", text: "कापूस पिकाची दुसरी फवारणी डोस प्रमाण काय असावे?", query: "कापूस पिकाची दुसरी फवारणी डोस प्रमाण काय असावे?" },
                    { icon: "🌧️", text: "कापूस पिकासाठी खत डोस वेळापत्रक?", query: "कापूस पिकासाठी खत डोस वेळापत्रक काय आहे?" }
                ];
            } else if (crop.includes("सोयाबीन") || crop.includes("soybean")) {
                return [
                    { icon: "🌾", text: "सोयाबीन पिवळा मोझॅक आल्यास पांढरी माशी नियंत्रण?", query: "सोयाबीन पिवळा मोझॅक आल्यास पांढरी माशी नियंत्रण औषध सांगा" },
                    { icon: "💊", text: "सोयाबीन शेंगा भरण्याच्या अवस्थेत कोणती फवारणी?", query: "सोयाबीन शेंगा भरण्याच्या अवस्थेत कोणती फवारणी घ्यावी?" },
                    { icon: "🌱", text: "सोयाबीन काढणीनंतर रब्बी पीक कोणते घ्यावे?", query: "सोयाबीन काढणीनंतर रब्बी पीक कोणते घ्यावे?" }
                ];
            } else if (intent.includes("weather")) {
                return [
                    { icon: "🌧️", text: "आगामी ३ दिवसांत पाऊस पडेल का?", query: "आगामी ३ दिवसांत पाऊस पडेल का?" },
                    { icon: "☔", text: "शेतात पावसाचे पाणी साचल्यास पीक संरक्षण उपाय?", query: "शेतात पावसाचे पाणी साचल्यास पीक संरक्षण उपाय सांगा" }
                ];
            } else {
                return [
                    { icon: "🏛️", text: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?", query: "नमो शेतकरी महासन्मान योजना अर्ज कसा करावा?" },
                    { icon: "🧪", text: "माती परीक्षण कसे करावे व रिपोर्ट NPK प्रमाण?", query: "माती परीक्षण कसे करावे व रिपोर्ट NPK प्रमाण काय?" },
                    { icon: "📈", text: "महाराष्ट्रातील आजचे ताजे बाजार भाव सांगा", query: "महाराष्ट्रातील आजचे ताजे बाजार भाव सांगा" }
                ];
            }
        }

        // Premium Answer Component
        function PremiumAnswer({ data, onSendQuery }) {
            const p = data?.premium;
            if (!p) return <div className="whitespace-pre-wrap text-xs md:text-sm leading-relaxed">{data?.answer || ""}</div>;
            const isIdentity = p.type === "identity";
            const isWeather = p.type === "weather_weekly";
            const isGreeting = p.type === "greeting";
            const isGeneral = p.type === "general";
            const latencyClass = p.meta?.latency_class || (p.meta?.latency_ms < 1000 ? "fast" : p.meta?.latency_ms < 3000 ? "medium" : "slow");

            const followUps = getSmartFollowUps(p);

            return (
                <div className="space-y-3.5">
                    <div className="flex flex-wrap items-center gap-2 pb-2 border-b border-emerald-900/40 text-xs">
                        <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold border shadow-sm ${isIdentity ? "bg-amber-950/60 text-amber-300 border-amber-700/60" : isWeather ? "bg-blue-950/60 text-blue-300 border-blue-700/60" : isGreeting ? "bg-purple-950/60 text-purple-300 border-purple-700/60" : isGeneral ? "bg-teal-950/60 text-teal-300 border-teal-700/60" : "bg-emerald-950/80 text-emerald-400 border-emerald-700/60"}`}>
                            {isIdentity ? "🏢 Identity" : isWeather ? "🌤 Weather • " + (p.meta?.city || "Pune") : isGreeting ? "💬 Greeting" : isGeneral ? "🌐 Global Knowledge" : `🌿 ${p.meta?.crop || "Agri"} • ${p.meta?.intent}`}
                        </span>
                        <span className="font-mono text-xs flex items-center gap-2 text-slate-400">
                            <span className={latencyClass === "fast" ? "latency-fast" : latencyClass === "medium" ? "latency-medium" : "latency-slow"}>
                                {formatSourceLabel(p.meta)}
                            </span>
                            {p.meta?.neural === false && (
                                <span className="px-1.5 py-0.5 rounded bg-slate-800 border border-slate-600 text-[10px] text-slate-400">no GPU</span>
                            )}
                        </span>
                    </div>

                    {data?.think && (
                        <details className="group bg-[#071209] border border-[#0d2814] rounded-xl overflow-hidden text-xs">
                            <summary className="flex items-center justify-between px-3.5 py-2.5 font-medium text-emerald-400/90 cursor-pointer hover:bg-emerald-950/40">
                                <span>🧠 CoT Reasoning ({p.meta?.latency_ms}ms)</span>
                                <span className="text-[10px] group-open:rotate-180 transition-transform">▼</span>
                            </summary>
                            <div className="p-3.5 border-t border-[#0d2814] bg-[#030904] font-mono text-xs text-emerald-300/80 whitespace-pre-wrap leading-relaxed">{data.think}</div>
                        </details>
                    )}

                    <div className="text-sm md:text-base font-bold text-white flex items-center gap-2">
                        <span>{isIdentity ? "🏢" : isWeather ? "🌤" : isGreeting ? "💬" : isGeneral ? "🌐" : "🌿"}</span>
                        <span>{p.title}</span>
                    </div>

                    <div className="premium-section bg-[#00C950]/10 border-[#00C950]/30">
                        <div className="flex gap-2.5">
                            <span className="text-base">✅</span>
                            <div className="flex-1">
                                <div className="text-xs font-bold uppercase tracking-wider text-[#00C950] mb-1">थेट उत्तर</div>
                                <div className="text-xs md:text-sm leading-relaxed font-semibold text-slate-100 whitespace-pre-wrap">{p.direct_answer}</div>
                            </div>
                        </div>
                    </div>

                    {p.sections?.map((sec, i) => (
                        <div key={i} className={`premium-section ${sec.color === 'blue' ? 'bg-blue-500/10 border-blue-500/25' : sec.color === 'green' ? 'bg-emerald-500/10 border-emerald-500/25' : 'bg-amber-500/10 border-amber-500/25'}`}>
                            <div className="flex gap-2.5">
                                <span className="text-base">{sec.icon}</span>
                                <div className="flex-1">
                                    <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-1 flex justify-between">
                                        <span>{sec.title}</span>
                                    </div>
                                    <div className="text-xs md:text-sm leading-relaxed text-slate-200 whitespace-pre-line">{sec.content}</div>
                                </div>
                            </div>
                        </div>
                    ))}

                    {/* SMART DYNAMIC AI RECOMMENDED FOLLOW-UP QUESTIONS */}
                    {followUps && followUps.length > 0 && (
                        <div className="pt-3 border-t border-emerald-900/50 space-y-2">
                            <div className="text-[11px] font-bold text-emerald-400 flex items-center gap-1.5">
                                <span>💡 AI शिफारसीत पुढील प्रश्न (Contextual Recommendations):</span>
                            </div>
                            <div className="flex flex-wrap gap-2">
                                {followUps.map((q, idx) => (
                                    <button key={idx} onClick={() => onSendQuery(q.query)} className="px-3 py-1.5 rounded-xl bg-slate-900/90 border border-emerald-500/30 hover:border-[#00C950] hover:bg-emerald-950/70 text-xs text-slate-200 transition-all text-left flex items-center gap-1.5 shadow-sm">
                                        <span>{q.icon}</span>
                                        <span>{q.text}</span>
                                    </button>
                                ))}
                            </div>
                        </div>
                    )}

                    <div className="pt-2.5 border-t border-slate-800/80 flex justify-between items-center text-xs text-slate-400">
                        <span>📌 {p.reference}</span>
                        <span>DipTech AI • Pune</span>
                    </div>
                </div>
            );
        }

        function App() {
            const [sessions, setSessions] = useState({});
            const [cur, setCur] = useState("");
            const [input, setInput] = useState("");
            const [loading, setLoading] = useState(false);
            const [errorMsg, setErrorMsg] = useState("");
            const [showSettings, setShowSettings] = useState(false);
            const [activeSettingsTab, setActiveSettingsTab] = useState("general");
            const [showImageModal, setShowImageModal] = useState(false);
            const [showVoiceModal, setShowVoiceModal] = useState(false);
            const [sidebarOpen, setSidebarOpen] = useState(false);
            const [searchFilter, setSearchFilter] = useState("");
            const [darkMode, setDarkMode] = useState(true);
            const [selectedImage, setSelectedImage] = useState(null);

            const [user, setUser] = useState(() => {
                const cached = localStorage.getItem("krushi_user");
                if (cached) {
                    try {
                        const parsed = sanitizeCachedUser(JSON.parse(cached));
                        if (!parsed) {
                            localStorage.removeItem("krushi_user");
                            return null;
                        }
                        return parsed;
                    } catch(e){}
                }
                return null;
            });
            const [showAuthModal, setShowAuthModal] = useState(false);
            const [gatewayHealth, setGatewayHealth] = useState(null);

            const [lang, setLang] = useState("mr");
            const [autoSpeak, setAutoSpeak] = useState(false);

            const chatEnd = useRef(null);

            // Live health for honest header metrics (P0-4)
            useEffect(() => {
                let cancelled = false;
                fetch(API_BASE + "/health")
                    .then(r => r.ok ? r.json() : null)
                    .then(j => { if (!cancelled) setGatewayHealth(j); })
                    .catch(() => { if (!cancelled) setGatewayHealth({ ok: false }); });
                return () => { cancelled = true; };
            }, []);

            useEffect(() => {
                if (!window.firebase || !firebase.auth) {
                    // No Firebase SDK: clear any legacy fake cache (except local demo UI)
                    if (!LOCAL_DEMO_UI) {
                        const c = localStorage.getItem("krushi_user");
                        if (c) {
                            try {
                                const p = JSON.parse(c);
                                if (sanitizeCachedUser(p) === null) localStorage.removeItem("krushi_user");
                            } catch(e) { localStorage.removeItem("krushi_user"); }
                        }
                    }
                    return;
                }
                const unsub = firebase.auth().onAuthStateChanged(async (u) => {
                    if (u) {
                        const uData = userFromFirebase(u);
                        setUser(uData);
                        localStorage.setItem("krushi_user", JSON.stringify(uData));

                        // Fetch user sessions from cloud (requires real ID token)
                        try {
                            const headers = await getAuthHeaders();
                            if (!headers.Authorization) {
                                createNewSession();
                                return;
                            }
                            const res = await fetch(API_BASE + "/api/sessions", { headers });
                            if (res.ok) {
                                const data = await res.json();
                                if (data && typeof data === "object" && Object.keys(data).length > 0) {
                                    const formatted = {};
                                    Object.entries(data).forEach(([sid, msgs]) => {
                                        formatted[sid] = {
                                            id: sid,
                                            title: msgs.length > 0 ? (msgs[0].content.slice(0, 24) + (msgs[0].content.length > 24 ? "..." : "")) : "नवीन संवाद",
                                            messages: msgs
                                        };
                                    });
                                    setSessions(formatted);
                                    setCur(Object.keys(formatted)[0]);
                                } else {
                                    createNewSession();
                                }
                            } else {
                                createNewSession();
                            }
                        } catch(err) {
                            createNewSession();
                        }
                    } else {
                        // Keep local-demo UI user only when explicitly in demo mode
                        if (LOCAL_DEMO_UI) {
                            const demo = sanitizeCachedUser(JSON.parse(localStorage.getItem("krushi_user") || "null"));
                            if (demo && demo.isDemo) {
                                setUser(demo);
                                return;
                            }
                        }
                        setUser(null);
                        localStorage.removeItem("krushi_user");
                        setSessions({});
                        createNewSession();
                    }
                });
                return () => unsub();
            }, []);

            useEffect(() => {
                const localData = localStorage.getItem("krushi_sessions");
                if (localData) {
                    try {
                        const parsed = JSON.parse(localData);
                        setSessions(parsed);
                        const keys = Object.keys(parsed);
                        if (keys.length > 0) { setCur(keys[0]); return; }
                    } catch(e) {}
                }
                
                // If user is currently signed in, the onAuthStateChanged listener will handle it.
                // Otherwise, create a blank session.
                setTimeout(() => {
                    if (!window.firebase || !firebase.auth() || !firebase.auth().currentUser) {
                        createNewSession();
                    }
                }, 1000);
            }, []);

            useEffect(() => {
                chatEnd.current?.scrollIntoView({ behavior: "smooth" });
            }, [sessions, cur, loading]);

            function createNewSession() {
                const id = "sess_" + Date.now();
                const newSess = { id, title: "नवीन संवाद", messages: [] };
                setSessions(prev => {
                    const updated = { [id]: newSess, ...prev };
                    saveSessions(updated, id);
                    return updated;
                });
                setCur(id);
                setSidebarOpen(false);
            }

            async function saveSessionToCloud(sessionId, messages) {
                if (!window.firebase || !firebase.auth() || !firebase.auth().currentUser) return;
                try {
                    const headers = await getAuthHeaders();
                    headers["Content-Type"] = "application/json";
                    await fetch(API_BASE + "/api/sessions", {
                        method: "POST",
                        headers,
                        body: JSON.stringify({
                            sessionId,
                            messages,
                            sessions: { [sessionId]: messages }
                        })
                    });
                } catch(e) {
                    console.warn("Background cloud session sync skipped:", e);
                }
            }

            function saveSessions(updated, changedSessionId = null) {
                try {
                    localStorage.setItem("krushi_sessions", JSON.stringify(updated));
                } catch(e) {}

                const targetSessionId = changedSessionId || cur;
                if (targetSessionId && updated[targetSessionId]) {
                    saveSessionToCloud(targetSessionId, updated[targetSessionId].messages);
                }
            }

            function send(forcedQuery = null) {
                const q = forcedQuery || input;
                if (!q.trim() || loading || !cur) return;

                // P0-1: require a real Firebase ID token for API chat (not localStorage fakes)
                const firebaseUser = getFirebaseUser();
                if (!firebaseUser) {
                    if (user?.isDemo || LOCAL_DEMO_UI) {
                        setShowAuthModal(true);
                        setErrorMsg("डेमो मोड: UI फक्त. API चॅटसाठी खरे Google लॉगिन आवश्यक आहे. (Demo UI cannot call /api/chat without Firebase.)");
                        return;
                    }
                    setShowAuthModal(true);
                    setErrorMsg("कृपया चॅट सुरू करण्यासाठी आधी Google लॉगिन करा (Please sign in with Google first)");
                    return;
                }

                const userMsg = { role: "user", content: q };
                const currentSession = sessions[cur] || { id: cur, title: q.slice(0, 24), messages: [] };
                const updatedMsgs = [...currentSession.messages, userMsg];
                const updatedTitle = currentSession.messages.length === 0 ? (q.length > 24 ? q.slice(0, 24) + "..." : q) : currentSession.title;

                const updatedSess = { ...currentSession, title: updatedTitle, messages: updatedMsgs };
                setSessions(prev => {
                    const u = { ...prev, [cur]: updatedSess };
                    saveSessions(u, cur);
                    return u;
                });

                if (!forcedQuery) setInput("");
                setLoading(true);
                setErrorMsg("");

                // P1-1: last 6 turns for multi-turn neural context (Node forwards to /infer)
                const recentHistory = (currentSession.messages || []).slice(-6).map(m => ({
                    role: m.role,
                    content: typeof m.content === "string" ? m.content.slice(0, 500) : ""
                })).filter(m => m.content);

                getAuthHeaders().then(authHeaders => {
                    if (!authHeaders.Authorization) {
                        throw new Error("Missing Firebase ID token — please sign in again");
                    }
                    const headers = { ...authHeaders, "Content-Type": "application/json" };
                    return fetch(API_BASE + "/api/chat", {
                        method: "POST",
                        headers,
                        body: JSON.stringify({ query: q, history: recentHistory })
                    });
                })
                .then(r => {
                    const ct = r.headers.get("content-type") || "";
                    if (r.status === 401) {
                        throw new Error("Unauthorized (401) — Google लॉगिन पुन्हा करा");
                    }
                    if (r.status === 429) {
                        throw new Error("Too many requests (429) — थोडा वेळ थांबा");
                    }
                    if (!r.ok || !ct.includes("json")) {
                        throw new Error(`HTTP ${r.status}: invalid response from server`);
                    }
                    return r.json();
                })
                .then(data => {
                    const botMsg = { role: "assistant", content: data.answer || data.raw_clean || "", data };
                    setSessions(prev => {
                        const sess = prev[cur] || updatedSess;
                        const uSess = { ...sess, messages: [...sess.messages, botMsg] };
                        const u = { ...prev, [cur]: uSess };
                        saveSessions(u);
                        return u;
                    });
                })
                .catch(err => {
                    const fallbackContent = "⚡ तात्पुरती त्रुटी: सर्वर कडून उत्तर मिळण्यात अडचण आली. कृपया थोड्या वेळाने पुन्हा प्रयत्न करा.";
                    const errorBotMsg = {
                        role: "assistant",
                        content: fallbackContent,
                        data: {
                            answer: fallbackContent,
                            premium: {
                                title: "⚡ तात्पुरती अचूकता त्रुटी",
                                direct_answer: "सर्वरशी संपर्क साधताना त्रुटी आली. कृपया नेटवर्क कनेक्शन किंवा सर्वर स्टेटस तपासा.",
                                type: "general",
                                reference: "AI Krushi Mitra System Advisory",
                                sections: [
                                    {
                                        title: "📋 त्रुटी तपशील (Technical Error)",
                                        content: String(err.message || err),
                                        color: "amber",
                                        icon: "⚠️"
                                    }
                                ],
                                meta: {
                                    neural: false,
                                    model_name: "client-error",
                                    mode: "error",
                                    source: "ui"
                                }
                            }
                        }
                    };
                    setSessions(prev => {
                        const sess = prev[cur] || updatedSess;
                        const uSess = { ...sess, messages: [...sess.messages, errorBotMsg] };
                        const u = { ...prev, [cur]: uSess };
                        saveSessions(u);
                        return u;
                    });
                    setErrorMsg("⚡ तात्पुरती त्रुटी: " + err.message);
                })
                .finally(() => setLoading(false));
            }

            function handleImageSelect(e) {
                const file = e.target.files[0];
                if (file) {
                    setSelectedImage(URL.createObjectURL(file));
                    setShowImageModal(true);
                }
            }

            // P0-4: voice is not live STT — show honest "coming soon" (no fake transcript send)
            function startVoiceRecording() {
                setShowVoiceModal(true);
            }

            function exportChatHistory() {
                const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(sessions, null, 2));
                const dlAnchorElem = document.createElement('a');
                dlAnchorElem.setAttribute("href", dataStr);
                dlAnchorElem.setAttribute("download", `ai_krushi_mitra_chat_history_${Date.now()}.json`);
                dlAnchorElem.click();
            }

            async function clearAllSessions() {
                if (confirm("तुम्हाला संपूर्ण संवाद इतिहास हटवायचा आहे का?")) {
                    const sessionIds = Object.keys(sessions);
                    setSessions({});
                    localStorage.removeItem("krushi_sessions");
                    createNewSession();

                    if (window.firebase && firebase.auth() && firebase.auth().currentUser) {
                        try {
                            const headers = await getAuthHeaders();
                            for (const sid of sessionIds) {
                                await fetch(API_BASE + `/api/sessions/${sid}`, {
                                    method: "DELETE",
                                    headers
                                });
                            }
                        } catch(e) {
                            console.error("Error clearing sessions in cloud:", e);
                        }
                    }
                }
            }

            const curMsgs = sessions[cur]?.messages || [];
            const filteredSessions = Object.values(sessions).filter(s => 
                !searchFilter || (s.title && s.title.toLowerCase().includes(searchFilter.toLowerCase()))
            );

            return (
                <div className={`flex h-screen overflow-hidden text-slate-100 text-xs md:text-sm ${darkMode ? "bg-[#040805]" : "bg-slate-900"}`}>
                    {sidebarOpen && <div onClick={() => setSidebarOpen(false)} className="fixed inset-0 bg-black/80 z-40 md:hidden backdrop-blur-sm"></div>}

                    {/* Left Sidebar */}
                    <aside className={`fixed md:static inset-y-0 left-0 w-[280px] bg-[#070D08] border-r border-[#00C950]/20 flex flex-col z-50 transition-transform duration-300 custom-scrollbar ${sidebarOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0"}`}>
                        <div className="p-4 border-b border-[#00C950]/20 flex items-center justify-between">
                            <div className="flex items-center gap-2.5">
                                <div className="w-9 h-9 rounded-xl bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center text-lg">🌿</div>
                                <div>
                                    <h1 className="font-extrabold brand-gradient text-base tracking-tight">AI Krushi Mitra</h1>
                                    <p className="text-[10px] text-slate-400 font-semibold">DipTech AI Pune</p>
                                </div>
                            </div>
                            <button onClick={() => setSidebarOpen(false)} className="md:hidden text-slate-400 p-1 hover:text-white">✕</button>
                        </div>

                        <div className="p-3.5 space-y-3">
                            <button onClick={createNewSession} className="w-full py-2.5 px-4 rounded-xl bg-[#00C950] hover:bg-[#00E65B] text-black font-extrabold text-xs md:text-sm flex items-center justify-center gap-2 shadow-lg shadow-[#00C950]/20 transition-all">
                                <span className="text-base">+</span><span>नवीन संवाद (New Chat)</span>
                            </button>

                            <div className="relative">
                                <input 
                                    type="text" 
                                    value={searchFilter} 
                                    onChange={e => setSearchFilter(e.target.value)} 
                                    placeholder="🔍 संवाद शोधा..." 
                                    className="w-full bg-[#0A140B] border border-emerald-950 rounded-xl px-3 py-2 text-xs text-slate-200 placeholder-slate-500 focus:border-[#00C950] outline-none"
                                />
                            </div>
                        </div>

                        <div className="flex-1 overflow-y-auto px-3 space-y-4 custom-scrollbar">
                            <div>
                                <div className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500 mb-2 px-1">संवाद इतिहास (CHAT HISTORY)</div>
                                <div className="space-y-1">
                                    {filteredSessions.map(s => (
                                        <button key={s.id} onClick={() => { setCur(s.id); setSidebarOpen(false); }} className={`w-full text-left p-2.5 rounded-xl text-xs transition-all flex items-center justify-between group ${s.id === cur ? "bg-[#00C950]/20 border border-[#00C950]/40 text-emerald-300 font-bold" : "hover:bg-slate-900/60 text-slate-300"}`}>
                                            <div className="flex items-center gap-2 min-w-0">
                                                <span>💬</span>
                                                <span className="truncate">{s.title || "नवीन संवाद"}</span>
                                            </div>
                                            <span className="text-[10px] text-slate-500 group-hover:text-slate-300">›</span>
                                        </button>
                                    ))}
                                </div>
                            </div>

                            <div>
                                <div className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500 mb-2 px-1">महत्वाचे (PINNED)</div>
                                <div className="space-y-1">
                                    <button onClick={() => send("नमो शेतकरी महासन्मान योजना माहिती व अर्ज")} className="w-full text-left p-2.5 rounded-xl text-xs hover:bg-slate-900/60 text-emerald-400 font-semibold flex items-center justify-between">
                                        <span className="flex items-center gap-2"><span>📌</span><span>कृषी योजना माहिती</span></span>
                                        <span>›</span>
                                    </button>
                                    <button onClick={() => send("पुणे APMC बाजार भाव आजचे")} className="w-full text-left p-2.5 rounded-xl text-xs hover:bg-slate-900/60 text-emerald-400 font-semibold flex items-center justify-between">
                                        <span className="flex items-center gap-2"><span>📌</span><span>बाजार भाव माहिती</span></span>
                                        <span>›</span>
                                    </button>
                                </div>
                            </div>


                        </div>

                        {/* User Profile Footer */}
                        <div className="p-3.5 border-t border-[#00C950]/20 bg-[#050A06]">
                            {user ? (
                                <button onClick={() => { setActiveSettingsTab("account"); setShowSettings(true); }} className="w-full flex items-center justify-between text-left hover:bg-slate-900/60 p-1.5 rounded-xl transition-all group">
                                    <div className="flex items-center gap-2.5 min-w-0">
                                        {user.photoURL ? (
                                            <img src={user.photoURL} alt={user.displayName} className="w-8 h-8 rounded-full object-cover border border-[#00C950]/60 shrink-0" />
                                        ) : (
                                            <div className="w-8 h-8 rounded-full bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center font-extrabold text-xs text-[#00C950] shrink-0">
                                                {(user.displayName || "DH").slice(0, 2).toUpperCase()}
                                            </div>
                                        )}
                                        <div className="min-w-0">
                                            <div className="font-bold text-xs truncate text-slate-100">{user.displayName}</div>
                                            <div className="text-[10px] text-emerald-400 truncate font-semibold">{user.email || "Google Account ✓"}</div>
                                        </div>
                                    </div>
                                    <span className="text-slate-500 text-xs group-hover:text-[#00C950]">⚙️</span>
                                </button>
                            ) : (
                                <button onClick={() => setShowAuthModal(true)} className="w-full flex items-center justify-between text-left bg-emerald-950/40 border border-emerald-500/30 hover:border-[#00C950] p-2 rounded-xl transition-all">
                                    <div className="flex items-center gap-2.5 min-w-0">
                                        <div className="w-8 h-8 rounded-full bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center font-extrabold text-xs text-[#00C950]">🔑</div>
                                        <div className="min-w-0">
                                            <div className="font-bold text-xs truncate text-emerald-300">Google लॉगिन करा</div>
                                            <div className="text-[10px] text-slate-400 truncate">१००% मोफत वापरासाठी</div>
                                        </div>
                                    </div>
                                    <span className="text-xs text-[#00C950]">➔</span>
                                </button>
                            )}
                        </div>
                    </aside>

                    {/* Main Content Area */}
                    <main className="flex-1 flex flex-col min-w-0 h-full">
                        {/* Top Header */}
                        <header className="h-[64px] border-b border-[#00C950]/20 px-4 md:px-6 flex items-center justify-between bg-[#070D08]/90 backdrop-blur-xl shrink-0 z-30">
                            <div className="flex items-center gap-3">
                                <button onClick={() => setSidebarOpen(true)} className="md:hidden p-2 rounded-xl bg-slate-900 border border-slate-800 text-emerald-400 text-base">☰</button>
                                <div className="flex items-center gap-2">
                                    <span className="text-xl">🌿</span>
                                    <div>
                                        <div className="flex items-center gap-2">
                                            <h2 className="font-bold text-sm md:text-base">AI Krushi Mitra</h2>
                                            <span className="px-2 py-0.5 rounded-full bg-emerald-950 border border-emerald-700/60 text-emerald-400 text-[10px] font-bold flex items-center gap-1">
                                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 live-pulse"></span> ऑनलाईन
                                            </span>
                                        </div>
                                        <div className="text-[11px] text-slate-400 flex items-center gap-2 font-medium">
                                            <span>🌿 AI Krushi Mitra</span>
                                            <span>•</span>
                                            <span>मराठी कृषी सहाय्यक</span>
                                        </div>
                                    </div>
                                </div>
                            </div>

                            {/* Top Header Controls & User Auth Badge — honest status (P0-4) */}
                            <div className="flex items-center gap-2.5">
                                <div className="hidden lg:flex items-center gap-3 px-3.5 py-1.5 rounded-xl glass-panel text-[11px] font-medium border border-emerald-950">
                                    <span className={`flex items-center gap-1 ${gatewayHealth?.ok ? "text-emerald-400" : gatewayHealth === null ? "text-slate-400" : "text-amber-400"}`}>
                                        <span className={`w-1.5 h-1.5 rounded-full ${gatewayHealth?.ok ? "bg-emerald-400 live-pulse" : "bg-slate-500"}`}></span>
                                        <b>API:</b> {gatewayHealth === null ? "checking…" : gatewayHealth?.ok ? "online" : "offline"}
                                    </span>
                                    <span className="text-slate-600">|</span>
                                    <span className="flex items-center gap-1 text-slate-400">☁️ <b>Path:</b> edge + neural</span>
                                    <span className="text-slate-600">|</span>
                                    <span className="flex items-center gap-1 text-slate-400">🛡️ <b>Auth:</b> Firebase</span>
                                </div>

                                {user ? (
                                    <button onClick={() => { setActiveSettingsTab("account"); setShowSettings(true); }} className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-emerald-950/80 border border-emerald-500/40 hover:border-emerald-400 transition-all text-xs">
                                        {user.photoURL ? (
                                            <img src={user.photoURL} alt={user.displayName} className="w-6 h-6 rounded-full object-cover border border-emerald-400" />
                                        ) : (
                                            <span className="w-6 h-6 rounded-full bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center font-bold text-[10px] text-[#00C950]">
                                                {(user.displayName || "??").slice(0, 2).toUpperCase()}
                                            </span>
                                        )}
                                        <span className="font-bold text-emerald-300 hidden sm:inline">{(user.displayName || "User").split(" ")[0]}</span>
                                        <span className={`text-[9px] px-1.5 py-0.5 rounded-md font-extrabold hidden md:inline ${user.verified ? "bg-emerald-500/20 text-emerald-400" : "bg-amber-500/20 text-amber-300"}`}>
                                            {user.isDemo ? "Demo UI" : user.verified ? "✓ Google" : "…"}
                                        </span>
                                    </button>
                                ) : (
                                    <button onClick={() => setShowAuthModal(true)} className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#00C950] hover:bg-[#00E65B] text-black font-extrabold text-xs shadow-lg shadow-[#00C950]/20 transition-all">
                                        <span>🔑</span>
                                        <span className="hidden sm:inline">Google लॉगिन</span>
                                        <span className="sm:hidden">लॉगिन</span>
                                    </button>
                                )}

                                <button onClick={() => { setActiveSettingsTab("general"); setShowSettings(true); }} className="px-3.5 py-1.5 rounded-xl bg-slate-900 border border-[#00C950]/30 text-[#00C950] text-xs font-bold transition-all flex items-center gap-1.5 hover:bg-[#00C950]/20">
                                    <span>⚙️</span><span className="hidden sm:inline">Settings</span>
                                </button>

                                <button onClick={() => setDarkMode(!darkMode)} className="p-2 rounded-xl bg-slate-900 border border-emerald-950 text-slate-300 hover:text-emerald-400 transition-all">
                                    {darkMode ? "☀️" : "🌙"}
                                </button>
                            </div>
                        </header>

                        {/* ULTRA PRO MAX LIGHT & SMOKE LASER SWEEP PROCESSING BAR */}
                        {loading && (
                            <div className="w-full relative overflow-hidden bg-[#061208] border-b border-[#00C950]/30 py-2.5 px-4 z-20">
                                <div className="absolute inset-0 smoke-effect"></div>
                                <div className="max-w-5xl mx-auto space-y-2 relative z-10">
                                    <div className="flex items-center justify-between text-xs font-bold">
                                        <span className="flex items-center gap-2 text-emerald-300">
                                            <span className="w-2 h-2 rounded-full bg-[#00C950] live-pulse"></span>
                                            <span>🧠 AI Krushi Mitra — generating answer…</span>
                                        </span>
                                        <span className="font-mono text-emerald-400 text-[11px] animate-pulse">edge / neural path…</span>
                                    </div>
                                    <div className="laser-beam-container">
                                        <div className="laser-beam"></div>
                                    </div>
                                </div>
                            </div>
                        )}

                        {/* Middle Content View */}
                        <div className="flex-1 overflow-y-auto p-4 md:p-8 bg-[#040805] custom-scrollbar">
                            {errorMsg && (
                                <div className="max-w-5xl mx-auto p-4 rounded-2xl bg-emerald-950/80 border border-emerald-500/40 text-emerald-300 text-xs leading-relaxed mb-6">
                                    <b>{errorMsg}</b>
                                </div>
                            )}

                            {curMsgs.length === 0 ? (
                                /* FULL 100% SPACIOUS HERO DASHBOARD */
                                <div className="max-w-5xl mx-auto space-y-7 pb-8">
                                    
                                    {/* Hero Title & Glowing Central Orb */}
                                    <div className="glass-panel p-6 md:p-10 text-center relative overflow-hidden flex flex-col items-center shadow-2xl">
                                        
                                        <div className="orb-wrapper mb-5">
                                            <div className="orb-glow"></div>
                                            <div className="orb-ring-outer"></div>
                                            <div className="orb-ring-inner"></div>
                                            <span className="text-5xl z-10">🌿</span>
                                        </div>

                                        <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5 mb-6 max-w-3xl w-full">
                                            <div className="glass-panel p-3 flex items-center gap-2.5 text-left hover:border-emerald-500 transition-all cursor-pointer" onClick={() => send("पिकांवरील कीड नियंत्रण व खत सल्ला सांगा")}>
                                                <span className="text-xl">🌿</span>
                                                <div><b className="text-xs text-emerald-300 block">कृषी सल्ला</b><span className="text-[10px] text-slate-400">विशेषज्ञ मार्गदर्शन</span></div>
                                            </div>
                                            <div className="glass-panel p-3 flex items-center gap-2.5 text-left hover:border-emerald-500 transition-all cursor-pointer" onClick={() => send("पानावरील रोग ओळख व उपचार सांगा")}>
                                                <span className="text-xl">🐛</span>
                                                <div><b className="text-xs text-emerald-300 block">रोग सल्ला</b><span className="text-[10px] text-slate-400">मजकूर प्रश्न (फोटो लवकरच)</span></div>
                                            </div>
                                            <div className="glass-panel p-3 flex items-center gap-2.5 text-left hover:border-emerald-500 transition-all cursor-pointer" onClick={() => send("या आठवड्याचा हवामान अंदाज काय आहे?")}>
                                                <span className="text-xl">🌧️</span>
                                                <div><b className="text-xs text-emerald-300 block">हवामान अंदाज</b><span className="text-[10px] text-slate-400">अचूक आणि वेळेवर</span></div>
                                            </div>
                                            <div className="glass-panel p-3 flex items-center gap-2.5 text-left hover:border-emerald-500 transition-all cursor-pointer" onClick={() => send("आजचे ताजे बाजार भाव सांगा")}>
                                                <span className="text-xl">📊</span>
                                                <div><b className="text-xs text-emerald-300 block">बाजार भाव</b><span className="text-[10px] text-slate-400">ताजे बाजार भाव</span></div>
                                            </div>
                                        </div>

                                        <h1 className="brand-gradient text-3xl md:text-5xl font-extrabold mb-2.5 tracking-tight">AI Krushi Mitra 🍃</h1>
                                        <p className="text-emerald-400 font-bold text-sm md:text-base mb-1.5">"महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी"</p>
                                        <p className="text-slate-400 text-xs md:text-sm max-w-lg">तुमच्या शेतीचा विश्वासू, ज्ञानाचा आणि उत्पादनाचा भागीदार</p>
                                    </div>

                                    {/* Category Cards Grid */}
                                    <div className="space-y-3.5">
                                        <h3 className="font-extrabold text-sm md:text-base text-slate-200">AI Kruti काय काय करू शकते?</h3>
                                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("कापूस व सोयाबीन पीक लागवड सल्ला")}>
                                                <div className="text-2xl mb-1">🌱</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">पीक सल्ला</b>
                                                <span className="text-[10px] text-slate-400">पीक निवड व लागवड</span>
                                            </div>
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("पानावरील रोग व कीड नियंत्रण")}>
                                                <div className="text-2xl mb-1">🪲</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">रोग सल्ला</b>
                                                <span className="text-[10px] text-slate-400">मजकूर · फोटो लवकरच</span>
                                            </div>
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("माती परीक्षण व खत मात्रा")}>
                                                <div className="text-2xl mb-1">🧪</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">माती आरोग्य</b>
                                                <span className="text-[10px] text-slate-400">माती परीक्षण व खते</span>
                                            </div>
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("पुणे हवामान अंदाज या आठवड्याचा")}>
                                                <div className="text-2xl mb-1">🌧️</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">हवामान अंदाज</b>
                                                <span className="text-[10px] text-slate-400">अचूक हवामान</span>
                                            </div>
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("कापूस सोयाबीन बाजार भाव आजचे")}>
                                                <div className="text-2xl mb-1">📈</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">बाजार भाव</b>
                                                <span className="text-[10px] text-slate-400">ताजे APMC भाव</span>
                                            </div>
                                            <div className="glass-panel p-3.5 glass-panel-hover cursor-pointer" onClick={() => send("नमो शेतकरी योजना अर्ज")}>
                                                <div className="text-2xl mb-1">🏛️</div>
                                                <b className="text-xs text-emerald-400 block mb-0.5">शासकीय योजना</b>
                                                <span className="text-[10px] text-slate-400">अनुदान माहिती</span>
                                            </div>
                                        </div>
                                    </div>

                                    {/* Stats Bar Grid */}
                                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                                        <div className="glass-panel p-3 text-center">
                                            <div className="text-xs font-bold text-emerald-400">👥 10 Lakh+</div>
                                            <div className="text-[10px] text-slate-400">शेतकरी लक्ष्य</div>
                                        </div>
                                        <div className="glass-panel p-3 text-center">
                                            <div className="text-xs font-bold text-emerald-400">🍃 100+</div>
                                            <div className="text-[10px] text-slate-400">पीक प्रकार</div>
                                        </div>
                                        <div className="glass-panel p-3 text-center">
                                            <div className="text-xs font-bold text-emerald-400">🪲 1000+</div>
                                            <div className="text-[10px] text-slate-400">रोग माहिती</div>
                                        </div>
                                        <div className="glass-panel p-3 text-center">
                                            <div className="text-xs font-bold text-emerald-400">🕒 24x7</div>
                                            <div className="text-[10px] text-slate-400">AI उपलब्ध</div>
                                        </div>
                                        <div className="glass-panel p-3 text-center col-span-2 sm:col-span-1">
                                            <div className="text-xs font-bold text-emerald-400">🎁 100%</div>
                                            <div className="text-[10px] text-slate-400">मोफत सेवा</div>
                                        </div>
                                    </div>

                                </div>
                            ) : (
                                /* ACTIVE CHAT MESSAGES DISPLAY */
                                <div className="max-w-5xl mx-auto space-y-5">
                                    {curMsgs.map((m, i) => (
                                        <div key={i} className={`flex gap-3.5 max-w-5xl mx-auto ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                                            {m.role === "assistant" && <div className="w-9 h-9 rounded-2xl bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center shrink-0 text-base mt-1">🌿</div>}
                                            <div className={`p-4 md:p-5 rounded-[22px] max-w-[92%] md:max-w-[850px] ${m.role === "user" ? "bg-slate-900 border border-slate-700 rounded-br-none text-xs md:text-sm" : "glass-panel rounded-bl-none shadow-xl"}`}>
                                                {m.role === "assistant" ? <PremiumAnswer data={m.data} onSendQuery={send} /> : <div className="text-xs md:text-sm leading-relaxed">{m.content}</div>}
                                            </div>
                                            {m.role === "user" && <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0 text-sm mt-1">👨‍🌾</div>}
                                        </div>
                                    ))}
                                    <div ref={chatEnd}></div>
                                </div>
                            )}
                        </div>

                        {/* HORIZONTAL DUAL LINE RECOMMENDED QUESTIONS TICKER */}
                        <div className="bg-[#050B06] border-t border-[#00C950]/20 py-2.5 px-3 space-y-2 shrink-0">
                            <div className="max-w-5xl mx-auto flex items-center justify-between text-[11px] font-bold text-slate-400 px-1">
                                <span className="flex items-center gap-1.5 text-emerald-400">
                                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 live-pulse"></span>
                                    <span>🔥 शिफारसीत शेती प्रश्न (RECOMMENDED TOP QUERIES):</span>
                                </span>
                                <span className="text-[10px] text-slate-500">स्लाईड करा ➔</span>
                            </div>

                            {/* Dual Line Scrollable Ticker */}
                            <div className="max-w-5xl mx-auto space-y-1.5 overflow-hidden">
                                {/* Line 1: Crop & Pest Recommendations */}
                                <div className="flex gap-2 overflow-x-auto no-scrollbar py-0.5">
                                    <button onClick={() => send("कापूस बोंड अळी निंबोळी अर्क फवारणी डोस काय आहे?")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-emerald-500/25 hover:border-[#00C950] hover:bg-emerald-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🐛</span><span>कापूस बोंड अळी फवारणी डोस</span>
                                    </button>
                                    <button onClick={() => send("सोयाबीन पिवळा मोझॅक रोग नियंत्रण औषध सांगा")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-amber-500/25 hover:border-amber-500 hover:bg-amber-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🌾</span><span>सोयाबीन पिवळा मोझॅक कीटकनाशक</span>
                                    </button>
                                    <button onClick={() => send("कांदा चाळ साठवणूक व सड रोखण्यासाठी उपाय सांगा")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-purple-500/25 hover:border-purple-500 hover:bg-purple-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🧅</span><span>कांदा साठवणूक व सड नियंत्रण</span>
                                    </button>
                                    <button onClick={() => send("मका पिकावरील अमेरिकन लष्करी अळी उपाय")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-yellow-500/25 hover:border-yellow-500 hover:bg-yellow-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🌽</span><span>मका लष्करी अळी नियंत्रण</span>
                                    </button>
                                    <button onClick={() => send("द्राक्ष बागेत डावणी मिलड्यू नियंत्रण फवारणी")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-teal-500/25 hover:border-teal-500 hover:bg-teal-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🍇</span><span>द्राक्ष डावणी मिलड्यू डोस</span>
                                    </button>
                                </div>

                                {/* Line 2: Weather, Schemes & Market Prices */}
                                <div className="flex gap-2 overflow-x-auto no-scrollbar py-0.5">
                                    <button onClick={() => send("या आठवड्याचा हवामान अंदाज व पाऊस किती पडेल?")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-blue-500/25 hover:border-blue-500 hover:bg-blue-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🌤️</span><span>साप्ताहिक हवामान व पाऊस अंदाज</span>
                                    </button>
                                    <button onClick={() => send("नमो शेतकरी महासन्मान योजना हप्ता स्टेटस व अर्ज")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-teal-500/25 hover:border-teal-500 hover:bg-teal-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🏛️</span><span>नमो शेतकरी योजना अर्ज व हप्ता</span>
                                    </button>
                                    <button onClick={() => send("माती आरोग्य पत्रिका NPK खत मात्रा प्रमाण")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-emerald-500/25 hover:border-[#00C950] hover:bg-emerald-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🧪</span><span>माती परीक्षण NPK खत प्रमाण</span>
                                    </button>
                                    <button onClick={() => send("महाराष्ट्रातील आजचे ताजे APMC बाजार भाव")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-green-500/25 hover:border-green-500 hover:bg-green-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>📈</span><span>आजचे ताजे APMC बाजार भाव</span>
                                    </button>
                                    <button onClick={() => send("who is dipak harane")} className="shrink-0 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-pink-500/25 hover:border-pink-500 hover:bg-pink-950/60 text-xs text-slate-200 transition-all flex items-center gap-1.5">
                                        <span>🏢</span><span>Dipak Harane (Founder & CEO)</span>
                                    </button>
                                </div>
                            </div>
                        </div>

                        {/* SINGLE FIXED BOTTOM FOOTER CHAT BOX */}
                        <div className="p-3 md:p-4 bg-[#070D08]/95 border-t border-[#00C950]/20 shrink-0">
                            <div className="max-w-5xl mx-auto flex items-center gap-2">
                                <button onClick={startVoiceRecording} title="आवाज (लवकरच / Coming soon)" className="p-2.5 rounded-xl bg-slate-900 border border-slate-700 hover:border-amber-500/50 text-slate-400 hover:text-amber-300 transition-all text-sm relative" aria-label="Voice coming soon">
                                    🎙️
                                    <span className="absolute -top-1 -right-1 text-[8px] px-1 rounded bg-amber-900/90 text-amber-200 border border-amber-700/50">soon</span>
                                </button>
                                <label title="फोटो रोग ओळख (लवकरच / Coming soon)" className="p-2.5 rounded-xl bg-slate-900 border border-slate-700 hover:border-amber-500/50 text-slate-400 hover:text-amber-300 cursor-pointer transition-all text-sm relative">
                                    📷
                                    <span className="absolute -top-1 -right-1 text-[8px] px-1 rounded bg-amber-900/90 text-amber-200 border border-amber-700/50">soon</span>
                                    <input type="file" accept="image/*" className="hidden" onChange={handleImageSelect} />
                                </label>
                                <button onClick={() => alert("📎 फाईल जोडणे लवकरच उपलब्ध होईल.\n\nFile attach is coming soon (not live yet).")} title="फाईल (लवकरच)" className="p-2.5 rounded-xl bg-slate-900 border border-slate-700 hover:border-amber-500/50 text-slate-400 transition-all text-sm hidden sm:inline-flex relative">
                                    📎
                                </button>
                                <button onClick={() => send("महाराष्ट्रातील शेतकरी योजना माहिती")} title="योजना प्रश्न पाठवा" className="p-2.5 rounded-xl bg-slate-900 border border-slate-700 hover:border-[#00C950] text-slate-300 hover:text-emerald-400 transition-all text-sm hidden sm:inline-flex">
                                    🌐
                                </button>

                                <input 
                                    value={input} 
                                    onChange={e => setInput(e.target.value)} 
                                    onKeyDown={e => e.key === "Enter" && send()} 
                                    placeholder="शेतीविषयक प्रश्न विचारा..." 
                                    className="flex-1 bg-slate-900 border border-slate-700 rounded-xl px-4 py-2.5 text-xs md:text-sm focus:border-[#00C950] outline-none" 
                                />
                                <button onClick={() => send()} disabled={loading} className="px-5 py-2.5 bg-[#00C950] hover:bg-[#00E65B] text-black font-extrabold rounded-xl text-xs md:text-sm shadow-lg shadow-[#00C950]/20 transition-all flex items-center gap-1.5">
                                    <span>पाठवा</span>
                                    <span>➤</span>
                                </button>
                            </div>
                        </div>

                        {/* Bottom Footer Bar */}
                        <footer className="py-2.5 px-4 bg-[#030604] border-t border-emerald-950/60 text-[10px] md:text-[11px] text-slate-500 flex flex-wrap justify-between items-center gap-2 shrink-0">
                            <div>© 2025 DipTech AI Pune. सर्व हक्क राखीव.</div>
                            <div className="flex items-center gap-3">
                                <span>🇮🇳 Made in India</span>
                                <span>•</span>
                                <button onClick={() => { setActiveSettingsTab("privacy"); setShowSettings(true); }} className="hover:text-slate-300">गोपनीयता (Privacy)</button>
                                <span>|</span>
                                <button onClick={() => { setActiveSettingsTab("general"); setShowSettings(true); }} className="hover:text-slate-300">अटी (Terms)</button>
                                <span>|</span>
                                <button onClick={() => { setActiveSettingsTab("identity"); setShowSettings(true); }} className="hover:text-slate-300">अभिप्राय (Feedback)</button>
                                <span>|</span>
                                <span>v1.0.0</span>
                            </div>
                        </footer>

                        {/* TOP-TIER DEDICATED FULL SETTINGS MODAL */}
                        {showSettings && (
                            <div className="fixed inset-0 bg-black/85 backdrop-blur-xl z-50 flex items-center justify-center p-3 md:p-6 animate-fade-in">
                                <div className="glass-panel max-w-4xl w-full h-[90vh] max-h-[700px] flex flex-col md:flex-row overflow-hidden border border-[#00C950]/40 shadow-2xl">
                                    
                                    <div className="w-full md:w-64 bg-[#050B06] border-b md:border-b-0 md:border-r border-[#00C950]/20 p-4 space-y-1.5 shrink-0 custom-scrollbar">
                                        <div className="flex items-center justify-between pb-3 border-b border-emerald-950/80 mb-2">
                                            <div className="flex items-center gap-2">
                                                <span className="text-lg">⚙️</span>
                                                <b className="font-extrabold text-sm brand-gradient">Settings & Suite</b>
                                            </div>
                                            <button onClick={() => setShowSettings(false)} className="md:hidden text-slate-400 hover:text-white">✕</button>
                                        </div>

                                        <button 
                                            onClick={() => setActiveSettingsTab("general")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "general" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>🌐</span><span>सामान्य व प्राधान्ये (General)</span>
                                        </button>

                                        <button 
                                            onClick={() => setActiveSettingsTab("model")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "model" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>🧠</span><span>मॉडेल व न्यूरल कोर (AI Core)</span>
                                        </button>

                                        <button 
                                            onClick={() => setActiveSettingsTab("tools")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "tools" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>🛠️</span><span>कृषी साधने व कॅल्क्युलेटर (Tools)</span>
                                        </button>

                                        <button 
                                            onClick={() => setActiveSettingsTab("identity")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "identity" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>🏢</span><span>कारपोरेट प्रोफाइल (Corporate)</span>
                                        </button>

                                        <button 
                                            onClick={() => setActiveSettingsTab("privacy")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "privacy" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>🛡️</span><span>गोपनीयता व डेटा (Privacy)</span>
                                        </button>

                                        <button 
                                            onClick={() => setActiveSettingsTab("account")} 
                                            className={`w-full text-left px-3.5 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2.5 transition-all ${activeSettingsTab === "account" ? "bg-[#00C950]/20 text-emerald-300 border border-[#00C950]/40" : "text-slate-300 hover:bg-slate-900/60"}`}
                                        >
                                            <span>👤</span><span>खाते व गूगल प्रोफाईल (Account)</span>
                                        </button>
                                    </div>

                                    <div className="flex-1 bg-[#040805] p-5 md:p-7 overflow-y-auto custom-scrollbar flex flex-col justify-between">
                                        <div>
                                            <div className="hidden md:flex justify-between items-center pb-4 border-b border-emerald-950/80 mb-6">
                                                <h3 className="font-extrabold text-base text-emerald-400 flex items-center gap-2">
                                                    {activeSettingsTab === "general" && "🌐 सामान्य व प्राधान्ये (General Preferences)"}
                                                    {activeSettingsTab === "model" && "🧠 मॉडेल व न्यूरल कोर Specs (AI Core Architecture)"}
                                                    {activeSettingsTab === "tools" && "🛠️ कृषी साधने व कॅल्क्युलेटर Suite (Agri Tools)"}
                                                    {activeSettingsTab === "identity" && "🏢 कारपोरेट प्रोफाइल व व्हिजन (DipTech AI Corporate)"}
                                                    {activeSettingsTab === "privacy" && "🛡️ गोपनीयता व डेटा सुरक्षा (Privacy & Data Export)"}
                                                    {activeSettingsTab === "account" && "👤 खाते व गूगल प्रोफाईल (Google User Credentials)"}
                                                </h3>
                                                <button onClick={() => setShowSettings(false)} className="text-slate-400 hover:text-white p-1">✕</button>
                                            </div>

                                            {activeSettingsTab === "general" && (
                                                <div className="space-y-5">
                                                    <div className="space-y-2">
                                                        <label className="text-xs font-bold text-slate-300 block">भाषा निवड (Primary Language)</label>
                                                        <select value={lang} onChange={e => setLang(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3.5 py-2.5 text-xs text-slate-200 outline-none focus:border-[#00C950]">
                                                            <option value="mr">मराठी (Marathi - Default)</option>
                                                            <option value="en">English (इंग्रजी)</option>
                                                            <option value="hi">हिंदी (Hindi)</option>
                                                        </select>
                                                    </div>

                                                    <div className="space-y-2 pt-2 border-t border-emerald-950/60">
                                                        <label className="text-xs font-bold text-slate-300 block">थीम मोड् (Theme Style)</label>
                                                        <div className="grid grid-cols-2 gap-3">
                                                            <button onClick={() => setDarkMode(true)} className={`p-3 rounded-xl border text-xs text-left ${darkMode ? "bg-emerald-950/60 border-[#00C950] text-emerald-300" : "bg-slate-900 border-slate-800 text-slate-400"}`}>
                                                                <b className="block">🌙 Dark Emerald Mode</b>
                                                                <span className="text-[10px]">OLED optimized dark mode</span>
                                                            </button>
                                                            <button onClick={() => setDarkMode(false)} className={`p-3 rounded-xl border text-xs text-left ${!darkMode ? "bg-emerald-950/60 border-[#00C950] text-emerald-300" : "bg-slate-900 border-slate-800 text-slate-400"}`}>
                                                                <b className="block">☀️ Midnight Blue Mode</b>
                                                                <span className="text-[10px]">High contrast mode</span>
                                                            </button>
                                                        </div>
                                                    </div>

                                                    <div className="space-y-3 pt-2 border-t border-emerald-950/60">
                                                        <div className="flex items-center justify-between">
                                                            <div>
                                                                <b className="text-xs text-slate-200 block">ऑटो-व्हॉईस प्रतिसाद (Auto-Speak Answer)</b>
                                                                <span className="text-[10px] text-slate-400">उत्तर आल्यावर स्वयंचलित आवाज ऐकवा</span>
                                                            </div>
                                                            <input type="checkbox" checked={autoSpeak} onChange={e => setAutoSpeak(e.target.checked)} className="w-4 h-4 accent-[#00C950]" />
                                                        </div>
                                                    </div>
                                                </div>
                                            )}

                                            {activeSettingsTab === "model" && (
                                                <div className="space-y-4">
                                                    <div className="p-3 rounded-xl bg-amber-950/30 border border-amber-800/40 text-[11px] text-amber-200/90 leading-relaxed">
                                                        Honest routing: many answers (greeting, weather, schemes, identity) are served by the <b>Node edge cache</b> without GPU.
                                                        Harder agri questions may call the neural infer service when available.
                                                    </div>
                                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                                                        <div className="p-3.5 rounded-xl bg-slate-900/80 border border-emerald-950">
                                                            <span className="text-[10px] text-slate-400 uppercase font-bold block mb-1">Public product</span>
                                                            <b className="text-emerald-300 font-bold text-xs">AI Krushi Mitra (chat)</b>
                                                        </div>
                                                        <div className="p-3.5 rounded-xl bg-slate-900/80 border border-emerald-950">
                                                            <span className="text-[10px] text-slate-400 uppercase font-bold block mb-1">Neural family (when used)</span>
                                                            <b className="text-emerald-300 text-xs">kv-agri-18m / Mini v3 18M Pro</b>
                                                        </div>
                                                        <div className="p-3.5 rounded-xl bg-slate-900/80 border border-emerald-950">
                                                            <span className="text-[10px] text-slate-400 uppercase font-bold block mb-1">Edge fast-path</span>
                                                            <b className="text-slate-200 text-xs">node-fast-path · weather / schemes / greet</b>
                                                        </div>
                                                        <div className="p-3.5 rounded-xl bg-slate-900/80 border border-emerald-950">
                                                            <span className="text-[10px] text-slate-400 uppercase font-bold block mb-1">Auth</span>
                                                            <b className="text-slate-200 text-xs">Firebase Google ID token required</b>
                                                        </div>
                                                    </div>
                                                    <div className="p-4 rounded-xl bg-[#07140B] border border-emerald-900/60 space-y-2 text-xs">
                                                        <b className="text-emerald-400 block">⚡ Latency (typical)</b>
                                                        <div className="flex justify-between text-slate-300 text-[11px]">
                                                            <span>Edge cache / weather:</span>
                                                            <b className="text-emerald-400 font-mono">~5–200ms</b>
                                                        </div>
                                                        <div className="flex justify-between text-slate-300 text-[11px]">
                                                            <span>Neural infer (when called):</span>
                                                            <b className="text-emerald-400 font-mono">seconds (GPU/CPU load)</b>
                                                        </div>
                                                    </div>
                                                </div>
                                            )}

                                            {activeSettingsTab === "tools" && (
                                                <div className="space-y-4">
                                                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                                        <div className="p-4 rounded-xl bg-slate-900 border border-emerald-900/60 space-y-2 hover:border-[#00C950] transition-all cursor-pointer" onClick={() => { setShowSettings(false); send("कापूस पिकासाठी प्रति एकर खत डोस कॅल्क्युलेटर"); }}>
                                                            <span className="text-2xl">🧪</span>
                                                            <b className="text-xs text-emerald-300 block">प्रति एकर खत डोस कॅल्क्युलेटर</b>
                                                            <p className="text-[11px] text-slate-400">युरिया, डीएपी, व पोटॅशचे लागवडीनुसार डोस प्रमाण काढा</p>
                                                        </div>
                                                        <div className="p-4 rounded-xl bg-slate-900 border border-emerald-900/60 space-y-2 hover:border-[#00C950] transition-all cursor-pointer" onClick={() => { setShowSettings(false); send("15 लिटर पंप फवारणी डोस कॅल्क्युलेटर सांगा"); }}>
                                                            <span className="text-2xl">💧</span>
                                                            <b className="text-xs text-emerald-300 block">फवारणी टँक डोस कॅल्क्युलेटर</b>
                                                            <p className="text-[11px] text-slate-400">15 लिटर चापाच्या पंपासाठी अचूक औषध प्रमाण</p>
                                                        </div>
                                                        <div className="p-4 rounded-xl bg-slate-900 border border-emerald-900/60 space-y-2 hover:border-[#00C950] transition-all cursor-pointer" onClick={() => { setShowSettings(false); send("गुंठा व एकर जमीन मोजणी कॅल्क्युलेटर"); }}>
                                                            <span className="text-2xl">📏</span>
                                                            <b className="text-xs text-emerald-300 block">जमीन क्षेत्र मोजणी रूपांतरक</b>
                                                            <p className="text-[11px] text-slate-400">गुंठा, एकर, व हेक्टर मोजणी रूपांतर</p>
                                                        </div>
                                                        <div className="p-4 rounded-xl bg-slate-900 border border-emerald-900/60 space-y-2 hover:border-[#00C950] transition-all cursor-pointer" onClick={() => { setShowSettings(false); send("महाराष्ट्र पीक कापणी व हवामान दिनदर्शिका"); }}>
                                                            <span className="text-2xl">📅</span>
                                                            <b className="text-xs text-emerald-300 block">पीक दिनदर्शिका व पेरणी वेळ</b>
                                                            <p className="text-[11px] text-slate-400">हंगामानुसार पेरणी व कापणी वेळापत्रक</p>
                                                        </div>
                                                    </div>
                                                </div>
                                            )}

                                            {activeSettingsTab === "identity" && (
                                                <div className="space-y-4">
                                                    <div className="p-5 rounded-2xl glass-panel space-y-3">
                                                        <div className="flex items-center gap-3">
                                                            <div className="w-12 h-12 rounded-2xl bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center font-extrabold text-base text-[#00C950]">DH</div>
                                                            <div>
                                                                <h4 className="font-extrabold text-base text-white">Dipak Harane</h4>
                                                                <p className="text-xs text-emerald-400 font-semibold">Founder & CEO • DipTech AI Pune</p>
                                                            </div>
                                                        </div>

                                                        <div className="pt-3 border-t border-emerald-950 space-y-2 text-xs text-slate-300">
                                                            <div><b>Product Name:</b> AI Krushi Mitra (AIKrushiMitra)</div>
                                                            <div><b>Company Address:</b> DipTech AI, Pimpri-Chinchwad, Pune - 411003</div>
                                                            <div><b>Corporate Mission:</b> "महाराष्ट्रातील १० लाख+ शेतकऱ्यांना ऑन-डिव्हाइस एआय तंत्रज्ञानाने सक्षम करणे."</div>
                                                            <div><b>Support Contact:</b> dipak@diptechai.com</div>
                                                        </div>
                                                    </div>
                                                </div>
                                            )}

                                            {activeSettingsTab === "privacy" && (
                                                <div className="space-y-4">
                                                    <div className="p-4 rounded-xl bg-emerald-950/40 border border-emerald-800/60 text-xs text-emerald-300 space-y-1">
                                                        <b>🛡️ On-Device Privacy Commitment:</b>
                                                        <p className="text-slate-300 text-[11px] leading-relaxed">
                                                            तुमचे संभाषण व शेती माहिती संपूर्ण गोपनीय राहते. डेटा कोणत्याही तृतीय पक्ष कंपनीला विकला जात नाही.
                                                        </p>
                                                    </div>

                                                    <div className="space-y-3 pt-2">
                                                        <button onClick={exportChatHistory} className="w-full py-2.5 px-4 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs text-slate-200 font-bold flex items-center justify-between transition-all">
                                                            <span>📥 संपूर्ण संवाद इतिहास एक्सपोर्ट करा (JSON)</span>
                                                            <span>Download</span>
                                                        </button>

                                                        <button onClick={clearAllSessions} className="w-full py-2.5 px-4 rounded-xl bg-red-950/40 hover:bg-red-950/80 border border-red-800/60 text-xs text-red-300 font-bold flex items-center justify-between transition-all">
                                                            <span>🗑️ सर्व संवाद इतिहास हटवा (Clear History)</span>
                                                            <span>Reset</span>
                                                        </button>
                                                    </div>
                                                </div>
                                            )}

                                            {activeSettingsTab === "account" && (
                                                <div className="space-y-5">
                                                    {user ? (
                                                        <div className="p-5 rounded-2xl glass-panel space-y-4">
                                                            <div className="flex items-center gap-4">
                                                                {user.photoURL ? (
                                                                    <img src={user.photoURL} alt={user.displayName} className="w-16 h-16 rounded-full object-cover border-2 border-[#00C950] shadow-lg" />
                                                                ) : (
                                                                    <div className="w-16 h-16 rounded-full bg-[#00C950]/20 border-2 border-[#00C950] flex items-center justify-center font-extrabold text-xl text-[#00C950]">
                                                                        {(user.displayName || "DH").slice(0, 2).toUpperCase()}
                                                                    </div>
                                                                )}
                                                                <div className="space-y-1">
                                                                    <h4 className="font-extrabold text-lg text-white flex items-center gap-2">
                                                                        <span>{user.displayName}</span>
                                                                        <span className={`text-[10px] px-2 py-0.5 rounded-full border font-bold ${user.verified ? "bg-emerald-500/20 border-emerald-500/40 text-emerald-400" : "bg-amber-500/20 border-amber-500/40 text-amber-300"}`}>
                                                                            {user.isDemo ? "Local demo (not Google)" : user.verified ? "Google Verified ✓" : "Unverified cache"}
                                                                        </span>
                                                                    </h4>
                                                                    <p className="text-xs text-emerald-400 font-semibold">{user.email || (user.isDemo ? "Demo — no email" : "Google Account")}</p>
                                                                    <p className="text-[10px] text-slate-400 font-mono">UID: {user.uid}</p>
                                                                </div>
                                                            </div>

                                                            <div className="pt-3 border-t border-emerald-950/80 space-y-2 text-xs text-slate-300">
                                                                <div className="flex justify-between py-1 border-b border-emerald-950/40">
                                                                    <span>खाते प्रकार (Account Tier):</span>
                                                                    <b className="text-emerald-400">Free farmer account</b>
                                                                </div>
                                                                <div className="flex justify-between py-1 border-b border-emerald-950/40">
                                                                    <span>माहिती सिंक (Cloud Syncing):</span>
                                                                    <b className={user.verified ? "text-emerald-400" : "text-amber-300"}>
                                                                        {user.verified ? "Active ✓" : "Local only (login required for cloud)"}
                                                                    </b>
                                                                </div>
                                                            </div>

                                                            <div className="pt-2 flex gap-3">
                                                                <button onClick={async () => { await logoutGoogle(); setShowSettings(false); }} className="flex-1 py-2.5 px-4 rounded-xl bg-red-950/50 hover:bg-red-900/80 border border-red-800/60 text-xs text-red-300 font-bold transition-all flex items-center justify-center gap-2">
                                                                    <span>🚪</span><span>लॉगआउट करा (Sign Out)</span>
                                                                </button>
                                                            </div>
                                                        </div>
                                                    ) : (
                                                        <div className="p-6 rounded-2xl glass-panel text-center space-y-4">
                                                            <div className="w-14 h-14 rounded-full bg-[#00C950]/20 border border-[#00C950]/40 flex items-center justify-center mx-auto text-2xl">🔑</div>
                                                            <div>
                                                                <h4 className="font-extrabold text-base text-white">Google खात्याने लॉगिन करा</h4>
                                                                <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">तुमचा संवाद इतिहास व शेतकरी प्रोफाईल सर्व उपकरणांवर सुरक्षित ठेवण्यासाठी लॉगिन करा.</p>
                                                            </div>
                                                            <button onClick={async () => { await loginWithGoogle(); }} className="py-3 px-6 rounded-xl bg-[#00C950] hover:bg-[#00E65B] text-black font-extrabold text-xs shadow-lg shadow-[#00C950]/20 transition-all inline-flex items-center gap-2">
                                                                <span>🔑</span><span>Continue with Google (गूगल ने लॉगिन)</span>
                                                            </button>
                                                        </div>
                                                    )}
                                                </div>
                                            )}

                                        </div>

                                        <div className="pt-4 border-t border-emerald-950/80 flex justify-between items-center text-xs text-slate-400">
                                            <span>AI Krushi Mitra v1.0.0</span>
                                            <button onClick={() => setShowSettings(false)} className="px-5 py-2 bg-[#00C950] font-bold rounded-xl text-black text-xs hover:bg-[#00E65B]">बंद करा (Close)</button>
                                        </div>
                                    </div>

                                </div>
                            </div>
                        )}

                        {showAuthModal && (
                            <div className="fixed inset-0 bg-black/85 backdrop-blur-xl z-50 flex items-center justify-center p-4 animate-fade-in">
                                <div className="glass-panel max-w-md w-full p-6 md:p-8 text-center space-y-5 border border-[#00C950]/40 shadow-2xl relative">
                                    <button onClick={() => setShowAuthModal(false)} className="absolute top-4 right-4 text-slate-400 hover:text-white p-1">✕</button>

                                    <div className="w-16 h-16 rounded-3xl bg-[#00C950]/20 border-2 border-[#00C950] flex items-center justify-center mx-auto text-3xl shadow-lg shadow-[#00C950]/20">
                                        🍃
                                    </div>

                                    <div>
                                        <h3 className="font-extrabold text-lg md:text-xl text-white brand-gradient">Google खात्याने लॉगिन करा</h3>
                                        <p className="text-xs text-emerald-400 font-bold mt-1">"महाराष्ट्रातील १००% मोफत कृषी AI साथी"</p>
                                    </div>

                                    <div className="space-y-2.5 text-xs text-left bg-[#050B06] p-4 rounded-2xl border border-emerald-950">
                                        <div className="flex items-center gap-2 text-slate-200">
                                            <span className="text-emerald-400 font-bold">⚡</span>
                                            <span><b>अमर्याद कृषी सल्ला:</b> पिकांवरील रोग व खत मात्रा शिफारस</span>
                                        </div>
                                        <div className="flex items-center gap-2 text-slate-200">
                                            <span className="text-emerald-400 font-bold">📜</span>
                                            <span><b>संवाद इतिहास जतन:</b> तुमचा इतिहास सर्व उपकरणांवर सिंक होईल</span>
                                        </div>
                                        <div className="flex items-center gap-2 text-slate-200">
                                            <span className="text-emerald-400 font-bold">🌾</span>
                                            <span><b>वैयक्तिक शेतकरी प्रोफाईल:</b> तुमच्या पिकांनुसार खास उत्तरे</span>
                                        </div>
                                    </div>

                                    <button onClick={async () => { const u = await loginWithGoogle(); if (u) setShowAuthModal(false); }} className="w-full py-3.5 px-5 rounded-xl bg-[#00C950] hover:bg-[#00E65B] text-black font-extrabold text-xs md:text-sm shadow-xl shadow-[#00C950]/25 transition-all flex items-center justify-center gap-2.5">
                                        <svg className="w-4 h-4" viewBox="0 0 24 24">
                                            <path fill="#000000" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                                            <path fill="#000000" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                                            <path fill="#000000" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.06H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.94l2.85-2.22.81-.63z"/>
                                            <path fill="#000000" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.06l3.66 2.84c.87-2.6 3.3-4.52 6.16-4.52z"/>
                                        </svg>
                                        <span>Continue with Google (गूगल ने पुढे जा)</span>
                                    </button>

                                    <div className="text-[10px] text-slate-500">
                                        लॉगिन करून तुम्ही आमच्या अटी व गोपनीयता धोरणास सहमती दर्शवता.
                                    </div>
                                </div>
                            </div>
                        )}

                        {showImageModal && (
                            <div className="fixed inset-0 bg-black/80 backdrop-blur-md z-50 flex items-center justify-center p-4">
                                <div className="glass-panel max-w-md w-full p-6 text-center space-y-4">
                                    <h3 className="font-bold text-sm text-amber-300">📷 फोटो रोग ओळख — लवकरच (Coming soon)</h3>
                                    {selectedImage && <img src={selectedImage} alt="Selected" className="max-h-48 rounded-xl mx-auto border border-amber-500/30 opacity-80" />}
                                    <p className="text-xs text-slate-300 leading-relaxed">
                                        Vision disease diagnosis is <b>not live yet</b>. Image is not uploaded or analyzed.
                                        You can ask a <b>text</b> question about leaf symptoms instead.
                                    </p>
                                    <div className="flex flex-col sm:flex-row gap-2">
                                        <button onClick={() => { setShowImageModal(false); send("पानावरील रोग लक्षणे व उपचार सल्ला सांगा"); }} className="flex-1 py-2 bg-[#00C950] font-bold rounded-xl text-black text-xs">मजकूर प्रश्न पाठवा</button>
                                        <button onClick={() => { setShowImageModal(false); setSelectedImage(null); }} className="px-4 py-2 bg-slate-800 text-slate-300 rounded-xl text-xs">बंद करा</button>
                                    </div>
                                </div>
                            </div>
                        )}

                        {showVoiceModal && (
                            <div className="fixed inset-0 bg-black/80 backdrop-blur-md z-50 flex items-center justify-center p-4">
                                <div className="glass-panel max-w-sm w-full p-6 text-center space-y-4">
                                    <div className="w-16 h-16 rounded-full bg-amber-500/15 border border-amber-500/50 flex items-center justify-center mx-auto text-2xl">🎙️</div>
                                    <h3 className="font-bold text-sm text-amber-300">आवाज इनपुट — लवकरच</h3>
                                    <p className="text-xs text-slate-400 leading-relaxed">
                                        Live speech-to-text is <b>not available yet</b>. Please type your question in Marathi or English.
                                    </p>
                                    <button onClick={() => setShowVoiceModal(false)} className="w-full py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-bold">समजले (OK)</button>
                                </div>
                            </div>
                        )}

                    </main>
                </div>
            );
        }

        const root = ReactDOM.createRoot(document.getElementById("root"));
        root.render(<App />);
    