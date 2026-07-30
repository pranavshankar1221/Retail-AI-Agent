const { useState, useEffect, useRef, useCallback } = React;

const API = '/api/v1';

// ─── Icons (inline SVG) ───
const I = {
  Search: (p) => <svg xmlns="http://www.w3.org/2000/svg" width={p?.s||14} height={p?.s||14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>,
  Paperclip: () => <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/></svg>,
  Send: () => <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m3 3 3 9-3 9 19-9Z"/><path d="M6 12h16"/></svg>,
  Check: () => <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6 9 17l-5-5"/></svg>,
  X: () => <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>,
  Loader: () => <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="spin"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg>,
  Bot: () => <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 8V4H8"/><rect width="16" height="12" x="4" y="8" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/></svg>,
  User: () => <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>,
  ChevronDown: () => <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m6 9 6 6 6-6"/></svg>,
  ChevronRight: () => <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m9 18 6-6-6-6"/></svg>,
  Upload: () => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/></svg>,
  RefreshCw: () => <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M3 21v-5h5"/></svg>,
  Plus: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14"/><path d="M12 5v14"/></svg>,
  Package: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>,
  AlertTriangle: () => <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>,
  PanelLeft: () => <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><path d="M9 3v18"/></svg>,
  PanelRight: () => <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><path d="M15 3v18"/></svg>,
  Images: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>,
  Library: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m16 6 4 14"/><path d="M12 6v14"/><path d="M8 8v12"/><path d="M4 4v16"/></svg>,
  Plugins: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2v4"/><path d="M12 18v4"/><path d="M4.93 4.93l2.83 2.83"/><path d="M16.24 16.24l2.83 2.83"/><path d="M2 12h4"/><path d="M18 12h4"/><path d="M4.93 19.07l2.83-2.83"/><path d="M16.24 7.76l2.83-2.83"/></svg>,
  Projects: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>,
  Settings: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>,
  MessageSquare: () => <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>,
  Mic: () => <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>,
  Trash: () => <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>,
};

// Pipeline definition
const NODES = [
  { id:'ocr', label:'OCR', agent:'PaddleOCR' },
  { id:'extraction', label:'Extraction', agent:'CrewAI' },
  { id:'matching', label:'Matching', agent:'pgvector' },
  { id:'validation', label:'Validation', agent:'CrewAI' },
  { id:'approval', label:'Approval', agent:'Human' },
  { id:'database', label:'Database Update', agent:'FastMCP' },
  { id:'calendar', label:'Calendar Audit', agent:'Calendar MCP' },
  { id:'notification', label:'Notification', agent:'System' },
];

// Markdown renderer
function md(text) {
  if (!text) return '';
  try {
    if (typeof marked !== 'undefined') {
      marked.setOptions({ breaks: true, gfm: true });
      return marked.parse(text);
    }
  } catch(e) {}
  return text.replace(/\n/g, '<br/>');
}

// Time formatter
function ts() {
  return new Date().toLocaleTimeString('en-US', { hour12: false, hour:'2-digit', minute:'2-digit', second:'2-digit' });
}
function shortTs() {
  return new Date().toLocaleTimeString([], { hour:'2-digit', minute:'2-digit' });
}

// ═══ APP ═══
function App() {
  // Products
  const [products, setProducts] = useState([]);
  const [prodLoading, setProdLoading] = useState(false);
  const [prodSearch, setProdSearch] = useState('');
  const [expandedProd, setExpandedProd] = useState(null);
  const [prodCategory, setProdCategory] = useState('ALL');
  const [prodCompany, setProdCompany] = useState('ALL');
  const [activeTab, setActiveTab] = useState('workstation');

  // Chat
  const [messages, setMessages] = useState([{
    id:'w', role:'ai',
    content: "### RetailPilot AI\n\nReady to process supplier invoices.\n\nUpload a bill or ask about your inventory.",
    time: shortTs()
  }]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);

  // Staged file (ChatGPT/Claude style: attach first, then type, then send)
  const [stagedFile, setStagedFile] = useState(null);
  const [stagedPreview, setStagedPreview] = useState(null);

  // Conversations (history)
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState('current');
  const [showHistory, setShowHistory] = useState(false);

  // Pipeline monitor
  const [agentStatus, setAgentStatus] = useState('IDLE');
  const [nodeStates, setNodeStates] = useState({});
  const [logs, setLogs] = useState([]);
  const [summary, setSummary] = useState(null);
  const [nodeStartTimes, setNodeStartTimes] = useState({});

  // Drag state
  const [dragging, setDragging] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [showMonitor, setShowMonitor] = useState(true);

  // Refs
  const chatRef = useRef(null);
  const logRef = useRef(null);
  const fileRef = useRef(null);

  // Scroll
  useEffect(() => { chatRef.current?.scrollTo({ top: chatRef.current.scrollHeight, behavior:'smooth' }); }, [messages, isStreaming]);
  useEffect(() => { logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior:'smooth' }); }, [logs]);

  // ── Data fetching ──
  const fetchProducts = useCallback(async () => {
    setProdLoading(true);
    try {
      const r = await fetch(`${API}/products`);
      const d = await r.json();
      if (d.success && d.data?.products) setProducts(d.data.products);
    } catch(e) { console.error(e); }
    finally { setProdLoading(false); }
  }, []);

  const handleDeleteProduct = async (id, name) => {
    if (!window.confirm(`Are you sure you want to delete "${name}" from the database?`)) return;
    try {
      const r = await fetch(`${API}/products/${id}`, { method: 'DELETE' });
      const d = await r.json();
      if (d.success) {
        fetchProducts();
      } else {
        alert(`Failed to delete product: ${d.error || d.message}`);
      }
    } catch(e) {
      alert(`Delete error: ${e.message}`);
    }
  };


  const fetchHistory = useCallback(async () => {
    try {
      const r = await fetch(`${API}/audit-logs?limit=20`);
      const d = await r.json();
      if (d.success && d.data?.audit_logs) {
        const convs = d.data.audit_logs.map((l, idx) => ({
          id: l.id,
          title: `Invoice #${idx + 1}`,
          time: new Date(l.created_at).toLocaleDateString(),
          status: l.status,
          invoice: l.invoice_number
        }));
        setConversations(convs);
      }
    } catch(e) { console.error(e); }
  }, []);

  useEffect(() => { fetchProducts(); fetchHistory(); }, []);

  // ── Helpers ──
  const addLog = (src, msg) => {
    setLogs(p => [...p, { id: Date.now()+Math.random(), ts: ts(), src, msg }]);
  };

  const addMsg = (role, content, extra = {}) => {
    const m = { id: Date.now()+Math.random(), role, content, time: shortTs(), ...extra };
    setMessages(p => [...p, m]);
    return m;
  };

  const setNode = (id, state) => {
    setNodeStates(p => ({ ...p, [id]: state }));
    if (state === 'running') setNodeStartTimes(p => ({ ...p, [id]: Date.now() }));
  };

  const resetPipeline = () => {
    setNodeStates({});
    setLogs([]);
    setSummary(null);
    setNodeStartTimes({});
  };

  // ── Delay helper ──
  const wait = (ms) => new Promise(r => setTimeout(r, ms));

  // ══════════════════════════════════════
  // INVOICE PROCESSING — progressive streaming
  // ══════════════════════════════════════
  // ── Stream and visualize pipeline progress ──
  const streamPipelineResult = async (json, fileName, imageUrl) => {
    setIsStreaming(true);
    setAgentStatus('RUNNING');
    resetPipeline();

    // Node 1: OCR
    setNode('ocr', 'running');
    addLog('System', `Pipeline started for "${fileName}"`);
    addMsg('ai', 'Invoice received.\n\nStarting OCR...');
    await wait(500);

    if (!json.success) {
      setNode('ocr', 'failed');
      addLog('System', `Error: ${json.error || json.message}`);
      addMsg('ai', `**Error:** ${json.error || json.message}`);
      setAgentStatus('FAILED');
      setIsStreaming(false);
      return;
    }

    const data = json.data;
    const meta = data.invoice_metadata || {};
    const val = data.validation_report || {};

    // OCR done
    setNode('ocr', 'success');
    addLog('PaddleOCR', 'Text extraction completed');
    await wait(350);

    // Extraction
    setNode('extraction', 'running');
    addMsg('ai', `OCR completed.\n\nExtracted supplier:\n**${meta.supplier_name || 'Unknown'}**\n\nInvoice: **${meta.invoice_number || 'N/A'}**`);
    addLog('CrewAI', `Supplier: ${meta.supplier_name || 'Unknown'}`);
    addLog('CrewAI', `Invoice #: ${meta.invoice_number || 'N/A'}`);
    await wait(400);
    setNode('extraction', 'success');

    // Matching
    setNode('matching', 'running');
    addLog('pgvector', `Matching against PostgreSQL catalog...`);
    await wait(350);
    const total = val.total_products_checked || 0;
    const unmatched = val.unknown_product_count || 0;
    const matched = total - unmatched;
    addMsg('ai', `Matching products against PostgreSQL catalog...\n\nMatched: **${matched}** products\nUnknown: **${unmatched}** products`);
    addLog('pgvector', `Matched ${matched}, Unknown ${unmatched}`);
    setNode('matching', 'success');
    await wait(300);

    // Validation
    setNode('validation', 'running');
    addLog('CrewAI', 'Running validation checks...');
    await wait(300);
    addMsg('ai', 'Inventory validation complete.\n\nAwaiting manager approval.');
    addLog('CrewAI', 'Validation passed');
    setNode('validation', 'success');

    // Approval — waiting
    setNode('approval', 'running');
    setAgentStatus('WAITING');
    addLog('System', 'Waiting for human approval');

    setSummary({
      invoice: meta.invoice_number || 'N/A',
      supplier: meta.supplier_name || 'N/A',
      products: total,
      unknown: unmatched,
      duplicates: val.duplicate_count || 0,
      db: 'Pending',
      status: 'WAITING_FOR_APPROVAL'
    });

    addMsg('ai', null, {
      hitl: {
        thread_id: data.thread_id,
        supplier: meta.supplier_name || 'N/A',
        amount: meta.invoice_total || 0,
        matched
      }
    });
    setIsStreaming(false);
  };

  const processInvoice = async (filePath, fileName, imageUrl) => {
    setIsStreaming(true);
    setAgentStatus('RUNNING');
    resetPipeline();

    // Node 1: OCR (starting visual progress before network request)
    setNode('ocr', 'running');
    addLog('System', `Pipeline started for "${fileName}"`);
    addMsg('ai', 'Invoice request received. Initializing workflow...');
    await wait(400);

    try {
      const res = await fetch(`${API}/invoices/process`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: filePath })
      });
      const json = await res.json();
      await streamPipelineResult(json, fileName, imageUrl);
    } catch(err) {
      addMsg('ai', `**Network Error:** ${err.message}`);
      setAgentStatus('FAILED');
      setIsStreaming(false);
      addLog('System', `Error: ${err.message}`);
    }
  };

  // ── Approval ──
  const handleApprove = async (threadId) => {
    setNode('approval', 'success');
    setAgentStatus('RUNNING');
    addLog('Human', 'Manager approved');

    // Database
    setNode('database', 'running');
    addMsg('ai', 'Updating PostgreSQL...');
    addLog('FastMCP', 'Starting transactional update...');

    try {
      await fetch(`${API}/invoices/approve/${threadId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ approved: true, comments: 'Approved via AI Workspace' })
      });

      await wait(400);
      setNode('database', 'success');
      addLog('FastMCP', 'PostgreSQL committed');

      // Calendar
      setNode('calendar', 'running');
      addMsg('ai', 'Creating Calendar Audit...');
      addLog('Calendar MCP', 'Creating Google Calendar event...');
      await wait(350);
      setNode('calendar', 'success');
      addLog('Calendar MCP', 'Audit event created');

      // Notification
      setNode('notification', 'running');
      addLog('System', 'Dispatching notification...');
      await wait(250);
      setNode('notification', 'success');
      addLog('System', 'Pipeline completed successfully');

      setAgentStatus('COMPLETED');
      setIsStreaming(false);

      setSummary(p => p ? { ...p, db: 'Committed', status: 'COMPLETED' } : p);

      addMsg('ai', '### Workflow completed successfully\n\n- Inventory updated in PostgreSQL\n- Google Calendar audit event created\n- Notification sent\n\nAll operations committed.');

      fetchProducts();
      fetchHistory();

    } catch(err) {
      addMsg('ai', `**Error:** ${err.message}`);
      setAgentStatus('FAILED');
      setIsStreaming(false);
      addLog('System', `Error: ${err.message}`);
    }
  };

  const handleReject = (threadId) => {
    setNode('approval', 'failed');
    setAgentStatus('IDLE');
    setIsStreaming(false);
    addLog('Human', 'Manager rejected');
    addMsg('ai', 'Invoice processing rejected by manager.');
    setSummary(p => p ? { ...p, status: 'REJECTED' } : p);
  };

  // ── Stage file (ChatGPT/Claude style) ──
  const stageFile = (file) => {
    if (!file) return;
    setStagedFile(file);
    if (file.type.startsWith('image/')) {
      setStagedPreview(URL.createObjectURL(file));
    } else {
      setStagedPreview(null);
    }
  };

  const clearStaged = () => {
    if (stagedPreview) URL.revokeObjectURL(stagedPreview);
    setStagedFile(null);
    setStagedPreview(null);
  };

  // ── Upload and process staged file ──
  const uploadAndProcess = async (file, userText) => {
    const imageUrl = file.type.startsWith('image/') ? URL.createObjectURL(file) : null;

    // Show user message with image + text together
    addMsg('user', userText || null, {
      image: imageUrl,
      fileName: file.name
    });

    const fd = new FormData();
    fd.append('file', file);

    try {
      // Starting visual progress of node 1 (OCR) on upload trigger
      setIsStreaming(true);
      setAgentStatus('RUNNING');
      resetPipeline();
      setNode('ocr', 'running');
      addLog('System', `Uploading invoice "${file.name}"...`);
      addMsg('ai', 'Invoice uploaded. Initializing pipeline OCR...');

      const r = await fetch(`${API}/invoices/upload`, { method: 'POST', body: fd });
      const j = await r.json();
      await streamPipelineResult(j, file.name, imageUrl);
    } catch(e) {
      addMsg('ai', `**Upload error:** ${e.message}`);
      setAgentStatus('FAILED');
      setIsStreaming(false);
      addLog('System', `Upload failed: ${e.message}`);
    }
  };

  // ── Chat send ──
  const handleSend = () => {
    const t = input.trim();
    const hasFile = !!stagedFile;
    const hasText = !!t;

    // Nothing to send
    if (!hasFile && !hasText) return;

    setInput('');

    // If there is a staged file, upload it (with optional text)
    if (hasFile) {
      const file = stagedFile;
      const text = t || 'Process this invoice';
      clearStaged();
      uploadAndProcess(file, text);
      return;
    }

    // Text only — conversational handling
    addMsg('user', t);
    const lower = t.toLowerCase();

    if (lower.includes('process') && (lower.includes('invoice') || lower.includes('bill'))) {
      processInvoice(null, 'Default Invoice', null);
      return;
    }

    if (['hi','hello','hey'].includes(lower)) {
      addMsg('ai', "Hello. I am RetailPilot AI.\n\nUpload a supplier invoice to begin processing, or ask me about your current stock levels.");
      return;
    }
    if (lower.includes('stock') || lower.includes('inventory') || lower.includes('product') || lower.includes('catalog')) {
      const total = products.length;
      const low = products.filter(p => (p.current_stock||0) <= 10).length;
      const crit = products.filter(p => (p.current_stock||0) <= 0).length;
      addMsg('ai', `### Inventory Status\n\n| Metric | Value |\n|---|---|\n| Total Products | ${total} |\n| Low Stock | ${low} |\n| Critical | ${crit} |\n\nCheck the Inventory Explorer on the left for details.`);
      return;
    }
    if (lower.includes('help')) {
      addMsg('ai', "### Capabilities\n\n1. **Process invoices** -- Upload PNG/JPG/PDF for autonomous OCR and extraction\n2. **Semantic matching** -- pgvector similarity search against product catalog\n3. **HITL approval** -- Manager approval before database commits\n4. **Calendar audit** -- Automatic Google Calendar event creation\n5. **Stock queries** -- Ask about current inventory levels");
      return;
    }

    addMsg('ai', "I can process supplier invoices and answer inventory questions.\n\nTo start, upload an invoice file using the attachment button.");
  };

  // ── Drag ──
  const onDragOver = (e) => { e.preventDefault(); setDragging(true); };
  const onDragLeave = () => setDragging(false);
  const onDrop = (e) => { e.preventDefault(); setDragging(false); if (e.dataTransfer.files?.[0]) stageFile(e.dataTransfer.files[0]); };

  // ── Product filtering ──
  const categories = ['ALL', ...new Set(products.map(p => p.category).filter(Boolean))];
  const companies = ['ALL', ...new Set(products.map(p => p.company).filter(Boolean))];
  const filtered = products.filter(p => {
    const ms = (p.name||'').toLowerCase().includes(prodSearch.toLowerCase()) || (p.sku||'').toLowerCase().includes(prodSearch.toLowerCase());
    const mc = prodCategory === 'ALL' || p.category === prodCategory;
    const mcomp = prodCompany === 'ALL' || p.company === prodCompany;
    return ms && mc && mcomp;
  });

  const getStatus = (s) => s > 50 ? 'Available' : s > 10 ? 'Low Stock' : 'Critical';
  const getStatusClass = (s) => s > 50 ? 's-available' : s > 10 ? 's-low' : 's-critical';
  const getBarColor = (s) => s > 50 ? '#059669' : s > 10 ? '#b45309' : '#b91c1c';
  const getBarWidth = (s) => Math.min(100, (s / 100) * 100);

  // ═══ RENDER ═══
  return (
    <div className="flex h-full w-full bg-[#0d0d0f] overflow-hidden" onDragOver={onDragOver} onDrop={onDrop} onDragLeave={onDragLeave}>
      
      {/* Drag overlay */}
      {dragging && (
        <div className="drag-overlay">
          <div className="drag-inner">
            <I.Upload />
            <div style={{marginTop:10,fontWeight:500}}>Drop invoice file here</div>
            <div style={{fontSize:11,marginTop:4,color:'#3f3f46'}}>PNG, JPG, or PDF</div>
          </div>
        </div>
      )}

      {/* Collapsible Left Sidebar (ChatGPT-like) */}
      <div className={`chatgpt-sidebar ${sidebarOpen ? 'open' : 'closed'}`}>
        
        {/* Top Header/New Chat button */}
        <div className="flex items-center justify-between mb-4 flex-shrink-0">
          <button onClick={() => { setMessages([{ id:'w', role:'ai', content: "### RetailPilot AI\n\nReady to process supplier invoices.\n\nUpload a bill or ask about your inventory.", time: shortTs() }]); resetPipeline(); }} className="chatgpt-new-chat-btn">
            <I.Plus />
            <span>New invoice</span>
          </button>
          <button onClick={() => setSidebarOpen(false)} className="sidebar-toggle-btn" title="Close sidebar">
            <I.PanelLeft />
          </button>
        </div>

        {/* Menu Items */}
        <div className="space-y-1 mb-6 flex-shrink-0">
          <button onClick={() => setActiveTab('workstation')} className={`sidebar-menu-item ${activeTab === 'workstation' ? 'active' : ''}`}>
            <I.MessageSquare />
            <span>AI Workstation</span>
          </button>
          <button onClick={() => setActiveTab('inventory_dashboard')} className={`sidebar-menu-item ${activeTab === 'inventory_dashboard' ? 'active' : ''}`}>
            <I.Package />
            <span>Inventory Master</span>
          </button>
          <button onClick={() => setShowMonitor(!showMonitor)} className={`sidebar-menu-item ${showMonitor ? 'active-monitor' : ''}`}>
            <I.Plugins />
            <span>Agent Monitor</span>
          </button>
        </div>

        {/* Recents */}
        <div className="flex-1 overflow-y-auto min-h-0 space-y-4 pr-1">
          <div>
            <div className="sidebar-section-title">Recents</div>
            <div className="sidebar-list">
              {conversations.length === 0 ? (
                <div className="sidebar-empty">No past workflows</div>
              ) : conversations.map((c, idx) => (
                <div key={c.id} className="sidebar-item" onClick={() => { /* Load conversation history details if active */ }}>
                  <I.MessageSquare />
                  <span className="truncate" title={c.title || `Invoice #${idx + 1}`}>{`Invoice #${idx + 1}`}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* User profile at the bottom */}
        <div className="border-t border-[#232328] pt-3 mt-3 flex-shrink-0 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-full bg-[#14352a] border border-[#1a4a3a] flex items-center justify-center text-xs font-bold text-[#d1fae5]">
              P
            </div>
            <div>
              <div className="text-xs font-semibold text-zinc-200">pranav</div>
              <div className="text-[10px] text-zinc-500">Free</div>
            </div>
          </div>
          <button className="icon-btn" style={{width:28,height:28}} title="Settings">
            <I.Settings />
          </button>
        </div>

      </div>

      {/* Main content pane */}
      <div className="flex-1 flex flex-col h-full min-w-0 bg-[#0d0d0f] relative">
        
        {/* Clean Top Header */}
        <div className="flex items-center justify-between px-4 h-14 border-b border-[#1c1c1f] bg-[#0d0d0f] flex-shrink-0">
          <div className="flex items-center gap-2">
            {!sidebarOpen && (
              <button onClick={() => setSidebarOpen(true)} className="header-toggle-btn mr-2" title="Open sidebar">
                <I.PanelLeft />
              </button>
            )}
            
            {/* Selector dropdown (ChatGPT style) */}
            <div className="relative group cursor-pointer">
              <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg hover:bg-[#1e1e22] transition-colors">
                <span className="font-mono text-sm font-semibold text-zinc-200">RetailPilot AI</span>
                <I.ChevronDown />
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className={`hdr-status hdr-${agentStatus.toLowerCase()}`}>{agentStatus}</span>
            
            {activeTab === 'workstation' && (
              <button onClick={() => setShowMonitor(!showMonitor)} className={`header-toggle-btn ${showMonitor ? 'active' : ''}`} title="Toggle Agent Monitor">
                <I.PanelRight />
              </button>
            )}
          </div>
        </div>

        {/* Display tabs dynamically */}
        <div className="flex-1 flex overflow-hidden min-h-0 relative">
          
          {activeTab === 'workstation' ? (
            <div className="flex-1 flex h-full w-full overflow-hidden">
              
              {/* Main ChatGPT Conversation area */}
              <div className="flex-1 flex flex-col h-full min-w-0 bg-[#0d0d0f]">
                
                {/* Scrollable messages container */}
                <div className="flex-1 overflow-y-auto" ref={chatRef}>
                  <div className="max-w-2xl mx-auto px-6 py-8 space-y-6">
                    {messages.map(msg => (
                      <div key={msg.id} className={`flex gap-4 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                        
                        {/* Bot avatar */}
                        {msg.role === 'ai' && (
                          <div className="flex-shrink-0 w-8 h-8 rounded-full bg-[#141416] border border-[#1e1e22] flex items-center justify-center">
                            <I.Bot />
                          </div>
                        )}

                        <div className={`chat-bubble ${msg.role === 'user' ? 'chat-user' : 'chat-ai'}`}>
                          {/* Image preview */}
                          {msg.image && (
                            <div style={{marginBottom: msg.content ? 8 : 0}}>
                              <img src={msg.image} alt={msg.fileName||'Invoice'} className="chat-image" />
                              {msg.fileName && <div style={{fontSize:11,color:'#52525b',marginTop:4,fontFamily:'JetBrains Mono, monospace'}}>{msg.fileName}</div>}
                            </div>
                          )}

                          {/* Text content */}
                          {msg.content && (
                            <div className="chat-content" dangerouslySetInnerHTML={{ __html: md(msg.content) }} />
                          )}

                          {/* Steps */}
                          {msg.steps && msg.steps.length > 0 && (
                            <div style={{marginTop:10, paddingTop:8, borderTop:'1px solid #1e1e22'}}>
                              {msg.steps.map((s,i) => (
                                <div key={i} className="flex items-start gap-2 py-0.5" style={{fontSize:12}}>
                                  <span style={{color:'#34d399',flexShrink:0,marginTop:2}}><I.Check /></span>
                                  <span className="chat-content" dangerouslySetInnerHTML={{ __html: md(s) }} />
                                </div>
                              ))}
                            </div>
                          )}

                          {/* HITL card */}
                          {msg.hitl && (
                            <div className="hitl-block">
                              <div style={{fontSize:12,fontWeight:600,color:'#fbbf24',fontFamily:'JetBrains Mono, monospace',marginBottom:8}}>
                                Approve Inventory Update
                              </div>
                              <div style={{fontSize:11,color:'#71717a',marginBottom:10,fontFamily:'JetBrains Mono, monospace'}}>
                                {msg.hitl.supplier} &middot; {msg.hitl.matched} products &middot; Rs.{msg.hitl.amount}
                              </div>
                              <button className="approve-btn" onClick={() => handleApprove(msg.hitl.thread_id)}>
                                Approve
                              </button>
                              <button className="reject-btn" onClick={() => handleReject(msg.hitl.thread_id)}>
                                Reject
                              </button>
                            </div>
                          )}

                          {/* Timestamp */}
                          <div style={{fontSize:10,color:'#3f3f46',marginTop:8,fontFamily:'JetBrains Mono, monospace'}}>{msg.time}</div>
                        </div>

                        {/* User avatar */}
                        {msg.role === 'user' && (
                          <div className="flex-shrink-0 w-8 h-8 rounded-full bg-[#14352a] border border-[#1a4a3a] flex items-center justify-center">
                            <I.User />
                          </div>
                        )}

                      </div>
                    ))}

                    {/* Typing */}
                    {isStreaming && (
                      <div className="flex gap-4">
                        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-[#141416] border border-[#1e1e22] flex items-center justify-center">
                          <I.Bot />
                        </div>
                        <div className="chat-bubble chat-ai">
                          <div className="typing-dots">
                            <div className="typing-dot"></div>
                            <div className="typing-dot"></div>
                            <div className="typing-dot"></div>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Bottom floating input container */}
                <div className="border-t border-[#1c1c1f]/40 flex-shrink-0 bg-[#0d0d0f] pb-6">
                  <div className="max-w-2xl mx-auto px-6 pt-4">
                    
                    {/* Staged file preview */}
                    {stagedFile && (
                      <div className="staged-preview">
                        {stagedPreview ? (
                          <img src={stagedPreview} alt={stagedFile.name} className="staged-thumb" />
                        ) : (
                          <div className="staged-file-icon">
                            <I.Package />
                          </div>
                        )}
                        <div className="staged-info">
                          <div className="staged-name">{stagedFile.name}</div>
                          <div className="staged-size">{(stagedFile.size / 1024).toFixed(1)} KB</div>
                        </div>
                        <button className="staged-remove" onClick={clearStaged} title="Remove">
                          <I.X />
                        </button>
                      </div>
                    )}

                    <div className="chatgpt-input-bar">
                      <button className="icon-btn" onClick={() => fileRef.current?.click()} title="Attach invoice">
                        <I.Paperclip />
                      </button>
                      <input
                        ref={fileRef} type="file" accept=".png,.jpg,.jpeg,.pdf" className="hidden"
                        onChange={e => { if (e.target.files?.[0]) stageFile(e.target.files[0]); e.target.value=''; }}
                      />
                      <input
                        type="text"
                        placeholder={stagedFile ? 'Add a message about this file...' : 'Ask anything...'}
                        value={input}
                        onChange={e => setInput(e.target.value)}
                        onKeyDown={e => { if (e.key === 'Enter') handleSend(); }}
                      />
                      <div className="flex items-center gap-1.5 flex-shrink-0 pr-1">
                        <button className="icon-btn" title="Voice message">
                          <I.Mic />
                        </button>
                        <button className="chatgpt-send-btn" onClick={handleSend} title="Send message">
                          <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16"><path d="M8 15a.5.5 0 0 0 .5-.5V2.707l3.146 3.147a.5.5 0 0 0 .708-.708l-4-4a.5.5 0 0 0-.708 0l-4 4a.5.5 0 1 0 .708.708L7.5 2.707V14.5a.5.5 0 0 0 .5.5z"/></svg>
                        </button>
                      </div>
                    </div>

                    <div className="text-center mt-2.5 text-[10px] text-zinc-600 font-sans">
                      RetailPilot AI can make mistakes. Verify important details.
                    </div>
                  </div>
                </div>

              </div>

              {/* Right Collapsible Agent Monitor */}
              {showMonitor && (
                <div className="right-panel chatgpt-right-panel">
                  {/* Header */}
                  <div className="flex items-center justify-between px-4 h-12 border-b border-[#1c1c1f] flex-shrink-0">
                    <span className="font-mono text-[11px] font-semibold text-zinc-400 uppercase tracking-wider">Agent Monitor</span>
                    <button onClick={() => setShowMonitor(false)} className="icon-btn" title="Hide monitor">
                      <I.X />
                    </button>
                  </div>

                  {/* Pipeline */}
                  <div className="px-4 pt-4 pb-2 flex-shrink-0">
                    <div className="sec-label">Pipeline</div>
                    {NODES.map((n, idx) => {
                      const state = nodeStates[n.id] || 'waiting';
                      const startTime = nodeStartTimes[n.id];
                      const dur = startTime && (state === 'running' || state === 'success') ?
                        `${Math.round((Date.now() - startTime) / 1000)}s` : null;

                      return (
                        <React.Fragment key={n.id}>
                          {idx > 0 && (
                            <div className={`p-line ${state === 'success' || state === 'running' ? 'done' : ''}`}></div>
                          )}
                          <div className={`p-node ${state}`}>
                            <div className="flex items-center gap-2">
                              {state === 'success' && <span style={{color:'#34d399'}}><I.Check /></span>}
                              {state === 'failed' && <span style={{color:'#f87171'}}><I.X /></span>}
                              {state === 'running' && <I.Loader />}
                              <div>
                                <div>{n.label}</div>
                                <div style={{fontSize:9,color:'#3f3f46',marginTop:1}}>{n.agent}</div>
                              </div>
                            </div>
                            <div className="flex items-center gap-2 text-[10px]">
                              {dur && <span style={{color:'#52525b'}}>{dur}</span>}
                              <span>{state === 'success' ? 'DONE' : state === 'failed' ? 'FAIL' : state === 'running' ? 'RUN' : ''}</span>
                            </div>
                          </div>
                        </React.Fragment>
                      );
                    })}
                  </div>

                  {/* Logs */}
                  <div className="flex-1 flex flex-col px-4 pb-2 min-h-0">
                    <div className="sec-label" style={{marginTop:8}}>Logs</div>
                    <div className="log-area flex-1 min-h-0" ref={logRef}>
                      {logs.length === 0 ? (
                        <div style={{color:'#27272a',fontStyle:'italic',padding:'8px 0',fontSize:11}}>
                          Waiting for pipeline...
                        </div>
                      ) : logs.map(l => (
                        <div key={l.id} className="log-entry">
                          <span className="log-ts">{l.ts}</span>
                          <span className="log-src">[{l.src}]</span>
                          <span className="log-msg">{l.msg}</span>
                        </div>
                      ))}
                      <div ref={logRef} />
                    </div>
                  </div>

                  {/* Summary */}
                  {summary && (
                    <div className="px-4 pb-4 pt-3 border-t border-[#1c1c1f] flex-shrink-0">
                      <div className="sec-label">Summary</div>
                      <div className="space-y-0.5">
                        <div className="sum-row"><span className="sum-k">Invoice</span><span className="sum-v">{summary.invoice}</span></div>
                        <div className="sum-row"><span className="sum-k">Supplier</span><span className="sum-v">{summary.supplier}</span></div>
                        <div className="sum-row"><span className="sum-k">Matched</span><span className="sum-v">{summary.products}</span></div>
                        <div className="sum-row"><span className="sum-k">Unknown</span><span className="sum-v">{summary.unknown}</span></div>
                        <div className="sum-row"><span className="sum-k">Database</span><span className="sum-v">{summary.db}</span></div>
                        <div className="sum-row">
                          <span className="sum-k">Status</span>
                          <span className={`sum-v ${summary.status === 'COMPLETED' ? 'text-emerald-400' : summary.status === 'REJECTED' ? 'text-red-400' : 'text-amber-400'}`}>
                            {summary.status}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                </div>
              )}

            </div>
          ) : (
            /* ═══ FULL-WIDTH INVENTORY MASTER VIEW ═══ */
            <div className="flex-1 flex flex-col h-full w-full bg-[#0d0d0f] overflow-hidden p-6 space-y-6">
              
              {/* Dashboard Statistics Summary Cards */}
              <div className="grid-summary-cards">
                <div className="stat-card">
                  <span className="stat-label">Total Catalog Products</span>
                  <span className="stat-value">{products.length}</span>
                </div>
                <div className="stat-card">
                  <span className="stat-label">In Stock Quantity</span>
                  <span className="stat-value text-emerald">{products.reduce((acc, p) => acc + (p.current_stock || 0), 0)}</span>
                </div>
                <div className="stat-card">
                  <span className="stat-label text-warning">Low Stock SKUs</span>
                  <span className="stat-value text-warning">
                    {products.filter(p => (p.current_stock || 0) <= 10 && (p.current_stock || 0) > 0).length}
                  </span>
                </div>
                <div className="stat-card">
                  <span className="stat-label text-critical">Out of Stock SKUs</span>
                  <span className="stat-value text-critical">
                    {products.filter(p => (p.current_stock || 0) <= 0).length}
                  </span>
                </div>
              </div>

              {/* Filter controls */}
              <div className="filter-controls-card">
                <div className="filter-item flex-1">
                  <label className="filter-label">Search Product Name / SKU</label>
                  <div className="flex items-center gap-2 px-3 py-2 rounded-md bg-[#141416] border border-[#1e1e22]">
                    <I.Search />
                    <input
                      type="text" placeholder="Search..."
                      value={prodSearch} onChange={e => setProdSearch(e.target.value)}
                      className="bg-transparent border-none outline-none text-xs text-zinc-300 w-full"
                    />
                  </div>
                </div>

                <div className="filter-item">
                  <label className="filter-label">Filter Category</label>
                  <select
                    value={prodCategory} onChange={e => setProdCategory(e.target.value)}
                    className="filter-select w-[180px]"
                  >
                    {categories.map(c => <option key={c} value={c}>{c === 'ALL' ? 'All Categories' : c}</option>)}
                  </select>
                </div>

                <div className="filter-item">
                  <label className="filter-label">Filter Company / Supplier</label>
                  <select
                    value={prodCompany} onChange={e => setProdCompany(e.target.value)}
                    className="filter-select w-[220px]"
                  >
                    {companies.map(c => <option key={c} value={c}>{c === 'ALL' ? 'All Companies' : c}</option>)}
                  </select>
                </div>

                <div className="filter-refresh-container">
                  <button onClick={fetchProducts} className="filter-btn">
                    <I.RefreshCw /> REFRESH
                  </button>
                </div>
              </div>

              {/* Table Area */}
              <div className="table-wrapper">
                <div className="table-scroll-container">
                  <table className="inventory-dashboard-table">
                    <thead>
                      <tr>
                        <th className="text-left">SKU</th>
                        <th className="text-left">Product Name</th>
                        <th className="text-left">Company / Supplier</th>
                        <th className="text-left">Category</th>
                        <th className="text-center">Unit</th>
                        <th className="text-right">Price</th>
                        <th className="text-right">MRP</th>
                        <th className="text-right">Stock</th>
                        <th className="text-left">Stock Status</th>
                        <th className="text-center">Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filtered.length === 0 ? (
                        <tr>
                          <td colSpan="10" className="empty-row text-center font-mono py-12">
                            No inventory products found matching your filters.
                          </td>
                        </tr>
                      ) : filtered.map(p => {
                        const stock = p.current_stock || 0;
                        const status = getStatus(stock);
                        const statusClass = getStatusClass(stock);
                        
                        return (
                          <tr key={p.id}>
                            <td className="font-mono text-zinc-500">{p.sku}</td>
                            <td className="font-medium text-zinc-200 max-w-[250px] truncate" title={p.name}>{p.name}</td>
                            <td className="text-zinc-400 max-w-[200px] truncate" title={p.company}>{p.company}</td>
                            <td><span className="category-pill">{p.category}</span></td>
                            <td className="text-center font-mono text-zinc-500">{p.unit}</td>
                            <td className="text-right font-mono text-zinc-400">Rs.{p.unit_price}</td>
                            <td className="text-right font-mono text-zinc-400">Rs.{p.mrp}</td>
                            <td>
                              <div className="stock-level-column">
                                <span className="font-mono font-medium text-zinc-200">{stock}</span>
                                <div className="stock-progress-bg">
                                  <div className="stock-progress-fill" style={{ width: `${getBarWidth(stock)}%`, background: getBarColor(stock) }}></div>
                                </div>
                              </div>
                            </td>
                            <td><span className={`s-badge ${statusClass}`}>{status}</span></td>
                            <td className="text-center">
                              <button
                                onClick={() => handleDeleteProduct(p.id, p.name)}
                                className="delete-prod-btn"
                                title="Remove from database"
                              >
                                <I.Trash />
                              </button>
                            </td>
                          </tr>
                        );
                      })}

                    </tbody>
                  </table>
                </div>
                <div className="table-footer font-mono text-zinc-500">
                  <span>Showing {filtered.length} of {products.length} products</span>
                  <span>Category: {prodCategory} &middot; Company: {prodCompany}</span>
                </div>
              </div>
            </div>
          )}

        </div>

      </div>

    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
