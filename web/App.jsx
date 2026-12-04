

import { useEffect, useRef, useState } from 'react'
import {
  LayoutDashboard, FolderOpen, Search, Settings, ShieldCheck, Sparkles,
  Clock3, Star, Trash2, Plus,
  ChevronRight, ChevronDown, HardDrive, ScanSearch, ArrowUpRight, Menu,
  X, SlidersHorizontal, Activity, LockKeyhole, CheckCircle2, CircleHelp,
  Files, Mic, Square, Volume2, VolumeX
} from 'lucide-react'
import './App.css'

function App() {
  const [activePage, setActivePage] = useState('Overview')
  const [search, setSearch] = useState('')
 const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 760)
  const [agentToken, setAgentToken] = useState(() => sessionStorage.getItem('sift_token') || '')
  const [agentPort, setAgentPort] = useState(() => sessionStorage.getItem('sift_port') || '8765')
  const [results, setResults] = useState(null)   // null = not searched yet
  const [loading, setLoading] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [folders, setFolders] = useState([])
  const [indexedFiles, setIndexedFiles] = useState([])
  const [folderInput, setFolderInput] = useState('')
  const [fileFilter, setFileFilter] = useState('')
  const [paused, setPaused] = useState(false)
  const [chunkCount, setChunkCount] = useState(0)
  const [scanBusy, setScanBusy] = useState(false)
  const [scanMessage, setScanMessage] = useState('')
  const [recording, setRecording] = useState(false)
  const [voiceBusy, setVoiceBusy] = useState(false)
  const [speakReplies, setSpeakReplies] = useState(true)
  const [conversation, setConversation] = useState([])
  const mediaRecorderRef = useRef(null)

  const menuItems = [
    { name: 'Overview', icon: LayoutDashboard },
    { name: 'Search', icon: Search },
    { name: 'Indexed Files', icon: FolderOpen },
    { name: 'Scan Policies', icon: ScanSearch },
  ]

  const libraryItems = [
    { name: 'Recent files', icon: Clock3 },
    { name: 'Starred', icon: Star },
    { name: 'Trash', icon: Trash2 },
  ]

  const fileNameFromPath = (filePath) => (filePath ? filePath.split(/[/\\]/).pop() : '')

  const renderSnippet = (text) =>
    text.split(/(\[[^\]]+\])/g).map((part, idx) =>
      part.startsWith('[') && part.endsWith(']') && part.length > 2 ? (
        <mark
          key={idx}
          style={{
            background: '#173D30',
            color: '#8BD7B7',
            padding: '0 4px',
            borderRadius: '4px',
          }}
        >
          {part.slice(1, -1)}
        </mark>
      ) : (
        part
      )
    )

  const handleTokenChange = (value) => {
    setAgentToken(value)
    sessionStorage.setItem('sift_token', value)
  }

  const handlePortChange = (value) => {
    setAgentPort(value)
    sessionStorage.setItem('sift_port', value)
  }

  const isSiftAgentHealthy = async (port) => {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/health`)
      if (!res.ok) return false
      const info = await res.json()
      return info?.service === 'sift-agent'
    } catch {
      return false
    }
  }

  const agentFetch = async (path, options = {}) => {
    const preferredPort = /^\d+$/.test(agentPort.trim()) ? agentPort.trim() : '8765'
    const token = (sessionStorage.getItem('sift_token') || agentToken).trim()
    const headers = { 'X-Sift-Token': token, ...(options.headers || {}) }
    const doFetch = (port) => fetch(`http://127.0.0.1:${port}${path}`, { ...options, headers })

    let activePort = preferredPort
    let res = null
    try {
      res = await doFetch(preferredPort)
      if (res.status === 404 && preferredPort === '8765' && (await isSiftAgentHealthy('8766'))) {
        activePort = '8766'
        res = await doFetch('8766')
      }
    } catch {
      if (preferredPort === '8765' && (await isSiftAgentHealthy('8766'))) {
        try {
          activePort = '8766'
          res = await doFetch('8766')
        } catch {
          res = null
        }
      }
    }
    return { res, activePort, preferredPort }
  }

  const refreshLibrary = async () => {
    const [fRes, filesRes, stRes] = await Promise.all([
      agentFetch('/folders'),
      agentFetch('/files?limit=500'),
      agentFetch('/status'),
    ])
    if (fRes.res?.ok) setFolders(await fRes.res.json())
    if (filesRes.res?.ok) setIndexedFiles(await filesRes.res.json())
    if (stRes.res?.ok) {
      const st = await stRes.res.json()
      setPaused(Boolean(st.paused))
      setChunkCount(Number(st.chunks || 0))
    }
    return fRes
  }

  useEffect(() => {
    let active = true
    Promise.resolve().then(() => {
      if (active) refreshLibrary()
    })
    return () => {
      active = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleOpenFile = async (filePath) => {
    const { res } = await agentFetch('/open', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: filePath }),
    })
    if (!res?.ok) {
      setSearchError('Could not open file from disk.')
    }
  }

  const pollScanUntilDone = async () => {
    let finished = false
    for (let i = 0; i < 1000; i += 1) {
      await new Promise((r) => setTimeout(r, 300))
      const { res } = await agentFetch('/scan/status')
      if (!res?.ok) break
      const st = await res.json()
      if (!st.running) {
        finished = true
        setScanMessage(
          `Scan complete: ${st.indexed} indexed, ${st.unchanged} unchanged, ${st.removed} removed, ${st.failed} failed.`
        )
        break
      }
      setScanMessage(st.total > 0 ? `Scanning files: ${st.done}/${st.total}...` : 'Discovering files...')
    }
    if (!finished) {
      setScanMessage('Scan is still running in the background. Click Refresh to check progress.')
    }
    await refreshLibrary()
  }

  const handleAddFolderAndScan = async (explicitPath) => {
    const targetPath = (explicitPath ?? folderInput).trim()
    if (!targetPath) {
      setScanMessage('Enter or browse a folder path first.')
      return
    }
    setScanBusy(true)
    setScanMessage('')
    const { res, preferredPort } = await agentFetch('/folders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: targetPath }),
    })
    if (!res) {
      setScanMessage(`Could not reach Sift agent on 127.0.0.1:${preferredPort}. Start the agent first.`)
      setScanBusy(false)
      return
    }
    if (res.status === 401) {
      setScanMessage('401 Unauthorized. Paste your ~/.sift/token in Settings.')
      setScanBusy(false)
      return
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      setScanMessage(err.detail || `Could not add folder (HTTP ${res.status}).`)
      setScanBusy(false)
      return
    }
    setFolderInput('')
    const scanCall = await agentFetch('/scan', { method: 'POST' })
    if (scanCall.res?.status === 202) {
      await pollScanUntilDone()
    } else if (scanCall.res?.status === 409) {
      const err = await scanCall.res.json().catch(() => ({}))
      setScanMessage(err.detail || 'Folder added, but scan is paused or already running.')
      await refreshLibrary()
    } else {
      await refreshLibrary()
    }
    setScanBusy(false)
  }

  const handleBrowseFolder = async () => {
    if (window.siftDesktop?.pickFolder) {
      const chosen = await window.siftDesktop.pickFolder()
      if (chosen) {
        setFolderInput(chosen)
        await handleAddFolderAndScan(chosen)
      }
    } else if (window.pywebview?.api?.pick_folder) {
      const chosen = await window.pywebview.api.pick_folder()
      if (chosen) {
        setFolderInput(chosen)
        await handleAddFolderAndScan(chosen)
      }
    } else {
      setScanMessage('Browser mode cannot open OS folder dialogs directly. Paste the folder path above and click Add & Scan.')
    }
  }

  const handleRemoveFolder = async (folderPath) => {
    setScanBusy(true)
    await agentFetch('/folders', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: folderPath }),
    })
    await refreshLibrary()
    setScanMessage(`Removed folder: ${folderPath}`)
    setScanBusy(false)
  }

  const handleTriggerScan = async () => {
    setScanBusy(true)
    setScanMessage('')
    const { res } = await agentFetch('/scan', { method: 'POST' })
    if (res?.status === 202) {
      await pollScanUntilDone()
    } else if (res?.status === 409) {
      const err = await res.json().catch(() => ({}))
      setScanMessage(err.detail || 'Scan refused (HTTP 409).')
    } else {
      setScanMessage('Could not start scan. Check agent connection and token.')
    }
    setScanBusy(false)
  }

  const handleTogglePause = async () => {
    const { res } = await agentFetch(paused ? '/resume' : '/pause', { method: 'POST' })
    if (res?.ok) {
      const data = await res.json()
      setPaused(Boolean(data.paused))
      setScanMessage(data.paused ? 'Indexing paused.' : 'Indexing resumed.')
    }
  }

  const handleDeleteIndex = async () => {
    setScanBusy(true)
    const { res } = await agentFetch('/index', { method: 'DELETE' })
    if (res?.ok) {
      setResults(null)
      await refreshLibrary()
      setScanMessage('Index cleared (files on disk untouched).')
    }
    setScanBusy(false)
  }

  const speakAnswer = (text) => {
    if (!speakReplies || typeof window === 'undefined' || !('speechSynthesis' in window) || !text) {
      return
    }
    window.speechSynthesis.cancel()
    const utter = new SpeechSynthesisUtterance(text)
    window.speechSynthesis.speak(utter)
  }

  const askConversational = async (questionText, { spoken = false } = {}) => {
    const q = (questionText ?? search).trim()
    if (!q) return
    setActivePage('Search')
    setLoading(true)
    setSearchError('')
    setResults(null)
    const historyPayload = conversation.slice(-6).map((t) => ({ role: t.role, text: t.text }))
    const { res, activePort, preferredPort } = await agentFetch('/voice/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ q, history: historyPayload, limit: 10 }),
    })

    if (!res) {
      setSearchError(`Could not reach Sift agent on 127.0.0.1:${preferredPort}. Start the agent first.`)
      setLoading(false)
      return
    }
    if (res.status === 401) {
      setSearchError('401 Unauthorized. Paste your ~/.sift/token in Settings.')
      setLoading(false)
      return
    }
    if (!res.ok) {
      setSearchError(`Agent on 127.0.0.1:${activePort} returned HTTP ${res.status}.`)
      setLoading(false)
      return
    }
    try {
      const data = await res.json()
      const sources = Array.isArray(data.sources) ? data.sources : []
      setResults(sources)
      setConversation((prev) => [
        ...prev,
        { role: 'user', text: q },
        { role: 'assistant', text: data.answer || '', grounded: Boolean(data.grounded) },
      ])
      setSearch('')
      if (spoken || speakReplies) {
        speakAnswer(data.answer || '')
      }
    } catch {
      setSearchError(`Invalid JSON response from 127.0.0.1:${activePort}.`)
    }
    setLoading(false)
  }

  const handleSearch = async () => {
    await askConversational(search)
  }

  const handleToggleMic = async () => {
    if (recording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop()
      setRecording(false)
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setSearchError('Microphone recording is not supported in this window.')
      return
    }
    setSearchError('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mime = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : ''
      const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      const chunks = []
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunks.push(e.data)
      }
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' })
        setVoiceBusy(true)
        let spokenText
        try {
          const { res } = await agentFetch('/voice/transcribe', {
            method: 'POST',
            headers: { 'Content-Type': blob.type || 'audio/webm' },
            body: blob,
          })
          if (!res || !res.ok) {
            const err = res ? await res.json().catch(() => ({})) : {}
            setSearchError(err.detail || 'Could not transcribe audio. Install agent/requirements-voice.txt.')
            return
          }
          const data = await res.json()
          spokenText = (data.text || '').trim()
        } catch {
          setSearchError('Could not reach local agent to transcribe audio.')
          return
        } finally {
          setVoiceBusy(false)
        }
        if (!spokenText) {
          setSearchError('Did not hear any speech. Try again.')
          return
        }
        setSearch(spokenText)
        await askConversational(spokenText, { spoken: true })
      }
      mediaRecorderRef.current = recorder
      recorder.start()
      setRecording(true)
    } catch {
      setSearchError('Microphone permission denied or unavailable.')
    }
  }

 const navigate = (page) => {
  setActivePage(page)
  if (page === 'Indexed Files' || page === 'Scan Policies') {
    refreshLibrary()
  }

  if (window.innerWidth <= 760) {
    setSidebarOpen(false)
  }
}
  

  const renderSearch = () => (
    <div className="ai-search-panel">
      <div className="ai-heading">
        <div className="ai-icon">
          <Sparkles size={21} />
        </div>
        <div>
          <span className="eyebrow">YOUR AI FILE ASSISTANT</span>
          <h2>Ask Sift anything.</h2>
          <p>Find information, understand documents and discover connections across your files.</p>
        </div>
      </div>

      <div className="ai-input-wrapper">
        <textarea
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              handleSearch()
            }
          }}
          placeholder="Ask a question about your files..."
          rows={2}
        />
        <div className="ai-input-bottom">
          <span>
            <LockKeyhole size={13} />{' '}
            {recording ? 'Listening... click Stop when done' : voiceBusy ? 'Transcribing locally...' : 'Your files stay on your device'}
          </span>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <button
              type="button"
              className="filter-button"
              title={speakReplies ? 'Mute spoken answers' : 'Enable spoken answers'}
              onClick={() => {
                const next = !speakReplies
                setSpeakReplies(next)
                if (!next && 'speechSynthesis' in window) window.speechSynthesis.cancel()
              }}
            >
              {speakReplies ? <Volume2 size={15} /> : <VolumeX size={15} />}
            </button>
            <button
              type="button"
              className="filter-button"
              onClick={handleToggleMic}
              disabled={voiceBusy || loading}
              style={recording ? { borderColor: '#F28B82', color: '#F28B82' } : undefined}
            >
              {recording ? <Square size={15} /> : <Mic size={15} />}
              {recording ? 'Stop' : 'Speak'}
            </button>
            <button className="ai-submit" onClick={handleSearch} disabled={loading || voiceBusy}>
              Ask Sift <ArrowUpRight size={16} />
            </button>
          </div>
        </div>
      </div>

      <div className="suggestions">
        <span className="suggestion-label">TRY ASKING</span>
        <div className="suggestion-list">
          {[
            'Summarise my lecture notes',
            'Find my recent project files',
            'What do my documents say about AI?'
          ].map((item) => (
            <button
              key={item}
              className="suggestion-chip"
              onClick={() => setSearch(item)}
            >
              <Sparkles size={13} /> {item}
            </button>
          ))}
        </div>
      </div>
    </div>
  )

  const renderOverview = () => (
    <>
      <section className="welcome-section">
        <div>
          <span className="eyebrow">YOUR PERSONAL FILE INTELLIGENCE</span>
          <h1>Your files. <span>Understood.</span></h1>
          <p>Welcome to your workspace. Everything you need to find, manage and understand your files.</p>
        </div>

        <div className="welcome-date">
          <div className="welcome-date-icon">
            <Activity size={18} />
          </div>
          <div>
            <strong>Workspace status</strong>
            <span><i className="online-dot" /> {paused ? 'Indexing paused' : 'Ready to discover'}</span>
          </div>
        </div>
      </section>

      {renderSearch()}
      {conversation.length > 0 && (
        <div
          style={{
            background: '#151B18',
            border: '1px solid #303B35',
            borderRadius: '13px',
            padding: '0.9rem 1.25rem',
            marginBottom: '1rem',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <strong style={{ fontSize: '0.85rem', color: '#8CCEB0' }}>Conversation</strong>
            <button
              className="text-button"
              style={{ fontSize: '0.78rem' }}
              onClick={() => {
                setConversation([])
                if ('speechSynthesis' in window) window.speechSynthesis.cancel()
              }}
            >
              New conversation
            </button>
          </div>
          {conversation.map((turn, idx) => (
            <div
              key={idx}
              style={{
                padding: '0.45rem 0',
                borderTop: idx > 0 ? '1px solid #26302B' : 'none',
                color: turn.role === 'user' ? '#F5F4EF' : '#C2CDC5',
                fontSize: '0.86rem',
                lineHeight: 1.5,
              }}
            >
              <strong style={{ color: turn.role === 'user' ? '#8BD7B7' : '#A7B0AA', marginRight: '6px' }}>
                {turn.role === 'user' ? 'You:' : 'Sift:'}
              </strong>
              {turn.text}
            </div>
          ))}
        </div>
      )}

      <section className="stats-grid">
        <div className="stat-card">
          <div className="stat-top">
            <span>Indexed files</span>
            <div className="stat-icon teal"><Files size={19} /></div>
          </div>
          <h2>{indexedFiles.length}</h2>
          <p>Files in your local index</p>
          <span className="stat-foot">
            {indexedFiles.length > 0 ? 'Searchable locally right now' : 'Waiting for your first scan'}
          </span>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Scanned folders</span>
            <div className="stat-icon yellow"><FolderOpen size={19} /></div>
          </div>
          <h2>{folders.length}</h2>
          <p>Folders connected to Sift</p>
          <span className="stat-foot">
            {folders.length > 0 ? 'Opt-in folders watched' : 'No folders configured yet'}
          </span>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Indexed chunks</span>
            <div className="stat-icon grey"><HardDrive size={19} /></div>
          </div>
          <h2>{chunkCount}</h2>
          <p>Passages stored in local FTS5</p>
          <span className="stat-foot">Local SQLite FTS5 index</span>
        </div>
      </section>

      <section className="content-grid">
        <div className="content-main">
          <div className="section-heading">
            <div>
              <h2>Quick actions</h2>
              <p>Get more out of your workspace.</p>
            </div>
          </div>

          <div className="quick-actions">
            <button className="quick-card" onClick={() => navigate('Scan Policies')}>
              <div className="quick-icon teal"><ScanSearch size={21} /></div>
              <div>
                <h3>Scan a folder</h3>
                <p>Choose folders for Sift to index and understand.</p>
              </div>
              <ChevronRight size={18} />
            </button>

            <button className="quick-card" onClick={() => navigate('Indexed Files')}>
              <div className="quick-icon yellow"><FolderOpen size={21} /></div>
              <div>
                <h3>Explore your files</h3>
                <p>Browse and manage your indexed documents.</p>
              </div>
              <ChevronRight size={18} />
            </button>

            <button className="quick-card" onClick={() => navigate('Search')}>
              <div className="quick-icon purple"><Sparkles size={21} /></div>
              <div>
                <h3>Ask Sift AI</h3>
                <p>Get answers from the information in your files.</p>
              </div>
              <ChevronRight size={18} />
            </button>
          </div>
        </div>

        <div className="privacy-panel">
          <div className="privacy-icon"><ShieldCheck size={23} /></div>
          <span className="eyebrow">YOUR PRIVACY MATTERS</span>
          <h3>Your files stay yours.</h3>
          <p>Sift is designed around local file processing. Your documents remain under your control.</p>
          <div className="privacy-divider" />
          <div className="privacy-detail">
            <CheckCircle2 size={16} />
            <span>Local-first architecture</span>
          </div>
          <div className="privacy-detail">
            <CheckCircle2 size={16} />
            <span>You control indexed folders</span>
          </div>
          <div className="privacy-detail">
            <CheckCircle2 size={16} />
            <span>Privacy-conscious design</span>
          </div>
        </div>
      </section>

      <section className="recent-section">
        <div className="section-heading">
          <div>
            <h2>Recent files</h2>
            <p>Your latest indexed documents will appear here.</p>
          </div>
          <button className="text-button" onClick={() => navigate('Indexed Files')}>
            View all <ArrowUpRight size={15} />
          </button>
        </div>

        <div className="empty-state">
          <div className="empty-icon"><FolderOpen size={25} /></div>
          <h3>Your workspace is waiting.</h3>
          <p>Once you scan a folder, your files will appear here.</p>
          <button className="primary-button" onClick={() => navigate('Scan Policies')}>
            <Plus size={16} /> Add your first folder
          </button>
        </div>
      </section>
    </>
  )

  const renderSearchPage = () => (
    <div className="page-content">
      <div className="page-intro">
        <span className="eyebrow">INTELLIGENT DISCOVERY</span>
        <h1>Search your knowledge.</h1>
        <p>Ask questions in everyday language. Sift helps you find information across your indexed files.</p>
      </div>
      {renderSearch()}
      {conversation.length > 0 && (
        <div
          style={{
            background: '#151B18',
            border: '1px solid #303B35',
            borderRadius: '13px',
            padding: '0.9rem 1.25rem',
            marginBottom: '1rem',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <strong style={{ fontSize: '0.85rem', color: '#8CCEB0' }}>Conversation</strong>
            <button
              className="text-button"
              style={{ fontSize: '0.78rem' }}
              onClick={() => {
                setConversation([])
                if ('speechSynthesis' in window) window.speechSynthesis.cancel()
              }}
            >
              New conversation
            </button>
          </div>
          {conversation.map((turn, idx) => (
            <div
              key={idx}
              style={{
                padding: '0.45rem 0',
                borderTop: idx > 0 ? '1px solid #26302B' : 'none',
                color: turn.role === 'user' ? '#F5F4EF' : '#C2CDC5',
                fontSize: '0.86rem',
                lineHeight: 1.5,
              }}
            >
              <strong style={{ color: turn.role === 'user' ? '#8BD7B7' : '#A7B0AA', marginRight: '6px' }}>
                {turn.role === 'user' ? 'You:' : 'Sift:'}
              </strong>
              {turn.text}
            </div>
          ))}
        </div>
      )}
      {loading && <p style={{ padding: '1rem', color: '#A7B0AA' }}>Searching local index...</p>}
      {searchError && (
        <div
          style={{
            padding: '0.9rem 1.2rem',
            marginBottom: '1rem',
            background: '#2B1618',
            border: '1px solid #5C282B',
            borderRadius: '12px',
            color: '#F2B8B5',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
          }}
        >
          <span>{searchError}</span>
          <button className="text-button" onClick={() => navigate('Settings')}>
            Open Settings
          </button>
        </div>
      )}
      {results !== null && results.length === 0 && !loading && (
        <p style={{ padding: '1rem', color: '#A7B0AA' }}>No matching indexed files found.</p>
      )}
      {results !== null && results.length > 0 && (
        <div
          className="search-results"
          style={{
            background: '#151B18',
            border: '1px solid #303B35',
            borderRadius: '13px',
            padding: '0.25rem 1.25rem',
            marginBottom: '1rem',
          }}
        >
          {results.map((r, i) => {
            const fullPath = r.file ?? r.path ?? ''
            return (
              <div
                key={fullPath || i}
                style={{
                  borderBottom: i < results.length - 1 ? '1px solid #303B35' : 'none',
                  padding: '0.9rem 0',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
                  <div style={{ fontWeight: 600, fontSize: '0.95rem', color: '#F5F4EF' }}>
                    {fileNameFromPath(fullPath) || 'Untitled result'}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    {typeof r.score === 'number' && (
                      <span style={{ fontSize: '0.78rem', color: '#8CCEB0' }}>
                        score {r.score.toFixed(2)}
                      </span>
                    )}
                    {fullPath && (
                      <button
                        className="text-button"
                        style={{ fontSize: '0.78rem' }}
                        onClick={() => handleOpenFile(fullPath)}
                      >
                        Open
                      </button>
                    )}
                  </div>
                </div>
                {Array.isArray(r.reasons) && r.reasons.length > 0 && (
                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '0.35rem' }}>
                    {r.reasons.map((reason) => (
                      <span
                        key={reason}
                        style={{
                          fontSize: '0.72rem',
                          color: '#8BD7B7',
                          background: '#173D30',
                          padding: '2px 7px',
                          borderRadius: '999px',
                        }}
                      >
                        {reason}
                      </span>
                    ))}
                  </div>
                )}
                {r.snippet && (
                  <div style={{ fontSize: '0.85rem', color: '#C2CDC5', marginTop: '0.35rem', lineHeight: 1.5 }}>
                    {renderSnippet(r.snippet)}
                  </div>
                )}
                {fullPath && (
                  <div style={{ fontSize: '0.75rem', color: '#8193A8', marginTop: '0.3rem', wordBreak: 'break-all' }}>
                    {fullPath}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
      <div className="search-info">
        <ShieldCheck size={19} />
        <div>
          <strong>Search runs locally</strong>
          <p>Results come from the Sift agent on 127.0.0.1:{agentPort || '8765'}. Your files never leave your device.</p>
        </div>
      </div>
    </div>
  )

  const renderFilesPage = () => {
    const visibleFiles = indexedFiles.filter((fp) =>
      fp.toLowerCase().includes(fileFilter.trim().toLowerCase())
    )
    return (
      <div className="page-content">
        <div className="page-intro page-intro-row">
          <div>
            <span className="eyebrow">YOUR DOCUMENT LIBRARY</span>
            <h1>Indexed files</h1>
            <p>Explore the documents Sift has indexed on your device ({indexedFiles.length} total).</p>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {indexedFiles.length > 0 && (
              <button className="filter-button" onClick={handleDeleteIndex} disabled={scanBusy}>
                <Trash2 size={16} /> Delete index
              </button>
            )}
            <button className="primary-button" onClick={() => navigate('Scan Policies')}>
              <Plus size={16} /> Add folder
            </button>
          </div>
        </div>

        <div className="file-toolbar">
          <div className="file-search">
            <Search size={17} />
            <input
              value={fileFilter}
              onChange={(e) => setFileFilter(e.target.value)}
              placeholder="Filter your files..."
            />
          </div>
          <button className="filter-button" onClick={refreshLibrary}>
            <SlidersHorizontal size={16} /> Refresh
          </button>
        </div>

        <div className="file-table">
          <div className="file-table-header">
            <span>Name</span>
            <span>Type</span>
            <span>Location</span>
            <span>Status</span>
            <span></span>
          </div>

          {visibleFiles.length === 0 ? (
            <div className="file-empty">
              <FolderOpen size={30} />
              <h3>No indexed files yet</h3>
              <p>Scan a folder to start building your searchable library.</p>
              <button className="primary-button" onClick={() => navigate('Scan Policies')}>
                <Plus size={16} /> Configure a folder
              </button>
            </div>
          ) : (
            <div style={{ padding: '0 1rem' }}>
              {visibleFiles.map((fp) => (
                <div
                  key={fp}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '1.5fr 0.6fr 2fr 0.7fr',
                    gap: '12px',
                    padding: '0.8rem 0',
                    borderBottom: '1px solid #303B35',
                    fontSize: '0.85rem',
                    alignItems: 'center',
                  }}
                >
                  <strong style={{ color: '#F5F4EF', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                    {fileNameFromPath(fp)}
                  </strong>
                  <span style={{ color: '#8CCEB0' }}>
                    {fp.includes('.') ? fp.split('.').pop().toUpperCase() : 'FILE'}
                  </span>
                  <span style={{ color: '#8193A8', wordBreak: 'break-all', fontSize: '0.78rem' }}>
                    {fp}
                  </span>
                  <span style={{ color: '#A7B0AA' }}>Indexed</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }

  const renderScanPage = () => (
    <div className="page-content">
      <div className="page-intro">
        <span className="eyebrow">LOCAL FILE INDEXING</span>
        <h1>Scan policies</h1>
        <p>Choose which folders Sift can access and index for intelligent discovery.</p>
      </div>

      <div className="scan-intro-card">
        <div className="scan-icon"><ScanSearch size={25} /></div>
        <div>
          <h2>Build your personal knowledge library.</h2>
          <p>Connect folders on your device. Sift can then organise and index supported files for search.</p>
        </div>
      </div>

      <div
        className="scan-empty"
        style={{ textAlign: 'left', alignItems: 'stretch', padding: '1.5rem' }}
      >
        <h3 style={{ marginBottom: '0.5rem' }}>Add a folder to index</h3>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          <input
            type="text"
            aria-label="Folder path"
            value={folderInput}
            onChange={(e) => setFolderInput(e.target.value)}
            placeholder="Paste folder path (e.g. C:\Dev\Sift\demo)"
            style={{
              flex: '1 1 260px',
              padding: '9px 12px',
              borderRadius: '9px',
              border: '1px solid #3A4540',
              background: '#202624',
              color: '#F5F4EF',
              fontSize: '13px',
            }}
          />
          {typeof window !== 'undefined' && (window.siftDesktop?.pickFolder || window.pywebview?.api?.pick_folder) && (
            <button className="filter-button" onClick={handleBrowseFolder} disabled={scanBusy}>
              <FolderOpen size={16} /> Browse
            </button>
          )}
          <button
            className="primary-button"
            onClick={() => handleAddFolderAndScan()}
            disabled={scanBusy}
          >
            <Plus size={16} /> {scanBusy ? 'Working...' : 'Add & Scan'}
          </button>
        </div>

        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          <button className="filter-button" onClick={handleTriggerScan} disabled={scanBusy}>
            <ScanSearch size={16} /> Scan now
          </button>
          <button className="filter-button" onClick={handleTogglePause}>
            <Activity size={16} /> {paused ? 'Resume indexing' : 'Pause indexing'}
          </button>
        </div>

        {scanMessage && (
          <p style={{ color: '#8BD7B7', fontSize: '0.85rem', marginBottom: '0.75rem' }}>
            {scanMessage}
          </p>
        )}

        {folders.length === 0 ? (
          <p style={{ color: '#A7B0AA', fontSize: '0.85rem' }}>
            No folders configured yet. Add a folder above to start indexing.
          </p>
        ) : (
          <div style={{ borderTop: '1px solid #303B35', paddingTop: '0.75rem' }}>
            {folders.map((fp) => (
              <div
                key={fp}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '10px',
                  padding: '0.5rem 0',
                  borderBottom: '1px solid #26302B',
                }}
              >
                <span style={{ color: '#F5F4EF', fontSize: '0.85rem', wordBreak: 'break-all' }}>
                  {fp}
                </span>
                <button
                  className="text-button"
                  onClick={() => handleRemoveFolder(fp)}
                  disabled={scanBusy}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="info-card">
        <ShieldCheck size={20} />
        <div>
          <strong>You're in control</strong>
          <p>Only folders you explicitly select should be indexed. You can change your scan policies at any time.</p>
        </div>
      </div>
    </div>
  )

  const renderSettingsPage = () => (
    <div className="page-content">
      <div className="page-intro">
        <span className="eyebrow">PERSONALISE YOUR WORKSPACE</span>
        <h1>Settings</h1>
        <p>Manage your Sift workspace preferences and privacy.</p>
      </div>

      <div className="settings-card">
        <div className="settings-row">
          <div className="settings-icon"><LockKeyhole size={19} /></div>
          <div>
            <strong>Local agent token and port</strong>
            <p>Paste the token from ~/.sift/token (sent via X-Sift-Token to 127.0.0.1 only, kept in sessionStorage for this window).</p>
            <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
              <input
                type="password"
                aria-label="Agent token"
                value={agentToken}
                onChange={(e) => handleTokenChange(e.target.value)}
                placeholder="Paste X-Sift-Token here"
                style={{
                  flex: '1 1 240px',
                  padding: '8px 11px',
                  borderRadius: '8px',
                  border: '1px solid #3A4540',
                  background: '#202624',
                  color: '#F5F4EF',
                  fontSize: '12px',
                }}
              />
              <input
                type="text"
                aria-label="Agent port"
                value={agentPort}
                onChange={(e) => handlePortChange(e.target.value)}
                placeholder="8765"
                style={{
                  width: '82px',
                  padding: '8px 11px',
                  borderRadius: '8px',
                  border: '1px solid #3A4540',
                  background: '#202624',
                  color: '#F5F4EF',
                  fontSize: '12px',
                }}
              />
            </div>
          </div>
          <span className="settings-status">{agentToken.trim() ? 'Token set' : 'Token missing'}</span>
        </div>
        <div className="settings-row">
          <div className="settings-icon"><ShieldCheck size={19} /></div>
          <div>
            <strong>Privacy and security</strong>
            <p>Review your local processing and file access preferences.</p>
          </div>
          <span className="settings-status">Local-first</span>
        </div>
        <div className="settings-row">
          <div className="settings-icon"><HardDrive size={19} /></div>
          <div>
            <strong>Storage preferences</strong>
            <p>Manage your indexed content and storage information.</p>
          </div>
          <ChevronRight size={18} />
        </div>
        <div className="settings-row">
          <div className="settings-icon"><Activity size={19} /></div>
          <div>
            <strong>Indexing preferences</strong>
            <p>Manage how and when your files are scanned.</p>
          </div>
          <ChevronRight size={18} />
        </div>
      </div>
    </div>
  )

  const pageContent = {
    'Overview': renderOverview,
    'Search': renderSearchPage,
    'Indexed Files': renderFilesPage,
    'Scan Policies': renderScanPage,
    'Settings': renderSettingsPage,
  }

  return (
    <div className="app-container">
      {sidebarOpen && (
        <div className="mobile-overlay" onClick={() => setSidebarOpen(false)} />
      )}

      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : 'sidebar-closed'}`}>
        <div className="brand">
          <div className="brand-icon"><Sparkles size={21} /></div>
          <div className="brand-name">sift<span>.</span></div>
          <button className="close-sidebar" onClick={() => setSidebarOpen(false)}>
            <X size={18} />
          </button>
        </div>

        <div className="workspace-switcher">
          <div className="workspace-avatar">S</div>
          <div>
            <strong>Personal workspace</strong>
            <span>Local device</span>
          </div>
          <ChevronDown size={15} />
        </div>

        <div className="sidebar-group">
          <span className="menu-label">WORKSPACE</span>
          <nav>
            {menuItems.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.name}
                  className={`nav-item ${activePage === item.name ? 'active' : ''}`}
                  onClick={() => navigate(item.name)}
                >
                  <Icon size={18} />
                  <span>{item.name}</span>
                  {activePage === item.name && <span className="active-indicator" />}
                </button>
              )
            })}
          </nav>
        </div>

        <div className="sidebar-group library-group">
          <span className="menu-label">YOUR LIBRARY</span>
          <nav>
            {libraryItems.map((item) => {
              const Icon = item.icon
              return (
                <button
                  key={item.name}
                  className={`nav-item ${activePage === item.name ? 'active' : ''}`}
                  onClick={() => navigate(item.name)}
                >
                  <Icon size={18} />
                  <span>{item.name}</span>
                </button>
              )
            })}
          </nav>
        </div>

        <div className="sidebar-bottom">
          <div className="privacy-card">
            <div className="privacy-card-top">
              <ShieldCheck size={19} />
              <span>PRIVACY FIRST</span>
            </div>
            <h4>Your files stay yours.</h4>
            <p>Your files remain under your control. Sift is designed with local-first processing.</p>
            <div className="privacy-status"><span /> Privacy-conscious design</div>
          </div>

          <button className="nav-item settings-link" onClick={() => navigate('Settings')}>
            <Settings size={18} />
            <span>Settings</span>
          </button>

          <div className="sidebar-footer">
            <span>SIFT v1.0</span>
            <span>Made for discovery.</span>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-toggle" onClick={() => setSidebarOpen(!sidebarOpen)}>
              <Menu size={20} />
            </button>
            <div className="breadcrumb">
              <span>Workspace</span>
              <ChevronRight size={14} />
              <strong>{activePage}</strong>
            </div>
          </div>

          <div className="topbar-right">
            <div className="device-status">
              <span className="online-dot" />
              Local device
            </div>
            <button className="help-button" title="Help"><CircleHelp size={19} /></button>
            <div className="avatar">S</div>
          </div>
        </header>

        <div className="dashboard">
          {pageContent[activePage] ? pageContent[activePage]() : (
            <div className="page-content">
              <div className="page-intro">
                <span className="eyebrow">YOUR LIBRARY</span>
                <h1>{activePage}</h1>
                <p>This section will display your {activePage.toLowerCase()}.</p>
              </div>
              <div className="empty-state">
                <FolderOpen size={30} />
                <h3>Nothing here just yet</h3>
                <p>This feature will be available when the relevant functionality is connected.</p>
                <button className="text-button" onClick={() => navigate('Overview')}>Back to overview</button>
              </div>
            </div>
          )}

          <footer className="app-footer">
            <span>© 2026 Sift</span>
            <span>Built for privacy. Designed for discovery.</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App


