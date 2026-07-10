import React, { useState, useEffect } from 'react';
import { GoogleLogin } from '@react-oauth/google';
import './App.css';

const API_BASE = 'http://localhost:8000';

function App() {
  const [token, setToken] = useState(localStorage.getItem('token') || '');
  const [user, setUser] = useState(null);
  
  // Auth Form State
  const [isLogin, setIsLogin] = useState(true);
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '' });
  const [authError, setAuthError] = useState('');
  
  // App States
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [statusText, setStatusText] = useState('');
  const [history, setHistory] = useState([]);
  const [activeVideo, setActiveVideo] = useState(null);
  const [activeTab, setActiveTab] = useState('summary');
  const [appError, setAppError] = useState('');

  // New Interactive States
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [sidebarWidth, setSidebarWidth] = useState(280);
  const [isResizing, setIsResizing] = useState(false);
  const [quizDifficulty, setQuizDifficulty] = useState('Medium');
  const [quizCount, setQuizCount] = useState('5');
  const [regeneratingQuiz, setRegeneratingQuiz] = useState(false);
  const [editingVideoId, setEditingVideoId] = useState(null);
  const [editTitle, setEditTitle] = useState('');

  // Interactive Quiz State
  const [quizAnswers, setQuizAnswers] = useState({}); // { questionIndex: selectedOption }
  const [quizSubmitted, setQuizSubmitted] = useState(false);

  // Chatbot State
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [isChatOpen, setIsChatOpen] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', 'dark');
  }, []);

  const startResizing = React.useCallback((e) => {
    setIsResizing(true);
  }, []);

  const stopResizing = React.useCallback(() => {
    setIsResizing(false);
  }, []);

  const resize = React.useCallback((e) => {
    if (isResizing) {
      const newWidth = Math.max(100, Math.min(600, e.clientX));
      setSidebarWidth(newWidth);
    }
  }, [isResizing]);

  useEffect(() => {
    window.addEventListener('mousemove', resize);
    window.addEventListener('mouseup', stopResizing);
    return () => {
      window.removeEventListener('mousemove', resize);
      window.removeEventListener('mouseup', stopResizing);
    };
  }, [resize, stopResizing]);

  useEffect(() => {
    if (token) {
      localStorage.setItem('token', token);
      fetchUser();
      fetchHistory();
    } else {
      localStorage.removeItem('token');
      setUser(null);
      setHistory([]);
      setActiveVideo(null);
    }
  }, [token]);

  const fetchUser = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/auth/me`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
        logout();
      }
    } catch {
      logout();
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/history`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setHistory(data);
      }
    } catch (err) {
      console.error('Failed to load history', err);
    }
  };

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError('');
    const endpoint = isLogin ? '/api/auth/login' : '/api/auth/signup';
    const payload = isLogin 
      ? { email: authForm.email, password: authForm.password }
      : authForm;

    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Authentication failed');
      }
      setToken(data.access_token);
    } catch (err) {
      setAuthError(err.message);
    }
  };

  const logout = () => {
    setToken('');
    setUser(null);
    setActiveVideo(null);
    setHistory([]);
  };

  const handleGoogleSuccess = async (credentialResponse) => {
    try {
      const res = await fetch(`${API_BASE}/api/auth/google`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: credentialResponse.credential })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Google Auth failed');
      setToken(data.access_token);
    } catch (err) {
      setAuthError(err.message);
    }
  };

  const togglePin = async (id, isPinned) => {
    await fetch(`${API_BASE}/api/videos/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
      body: JSON.stringify({ is_pinned: !isPinned })
    });
    fetchHistory();
  };

  const deleteVideo = async (id) => {
    if(!window.confirm('Delete this video permanently?')) return;
    await fetch(`${API_BASE}/api/videos/${id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    });
    if(activeVideo?.video_id === id) setActiveVideo(null);
    fetchHistory();
  };

  const submitRename = async (id) => {
    if(!editTitle.trim()) { setEditingVideoId(null); return; }
    await fetch(`${API_BASE}/api/videos/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
      body: JSON.stringify({ title: editTitle })
    });
    if (activeVideo?.video_id === id) {
       setActiveVideo({ ...activeVideo, title: editTitle });
    }
    setEditingVideoId(null);
    fetchHistory();
  };

  const pollJob = async (jobId, onComplete, onError, onProgress) => {
    const startTime = Date.now();
    const TIMEOUT_MS = 3 * 60 * 1000; // 3 minutes timeout
    
    const pollInterval = setInterval(async () => {
      // Timeout protection
      if (Date.now() - startTime > TIMEOUT_MS) {
        clearInterval(pollInterval);
        onError("Processing timeout. Please try again.");
        return;
      }
      
      try {
        const res = await fetch(`${API_BASE}/api/jobs/${jobId}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!res.ok) {
          clearInterval(pollInterval);
          onError("Failed to check job status.");
          return;
        }
        const data = await res.json();
        
        if (onProgress && data.status) {
          onProgress(data.status);
        }
        
        if (data.status === 'completed') {
          clearInterval(pollInterval);
          onComplete(data.result);
        } else if (data.status === 'failed') {
          clearInterval(pollInterval);
          onError(data.error_message || "Background processing failed.");
        }
      } catch (err) {
        clearInterval(pollInterval);
        onError(err.message);
      }
    }, 2000);
    return pollInterval;
  };

  const handleRegenerateQuiz = async () => {
    if(!activeVideo) return;
    setRegeneratingQuiz(true);
    setAppError('');
    const finalCount = Math.min(100, Math.max(1, parseInt(quizCount) || 5));
    try {
      const response = await fetch(`${API_BASE}/api/videos/${activeVideo.video_id}/quiz`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ difficulty: quizDifficulty, question_count: finalCount })
      });
      if (!response.ok) throw new Error('Failed to regenerate quiz');
      const data = await response.json();
      
      pollJob(data.job_id, async (result) => {
        // Refresh history to get updated download IDs from server
        const histRes = await fetch(`${API_BASE}/api/history`, {
          headers: { 'Authorization': `Bearer ${token}` }
        });
        if (histRes.ok) {
          const histData = await histRes.json();
          setHistory(histData);
          const updated = histData.find(v => v.video_id === activeVideo.video_id);
          if (updated) {
            setActiveVideo(updated);
          }
        } else {
          fetchHistory();
        }
        setQuizAnswers({});
        setQuizSubmitted(false);
        setRegeneratingQuiz(false);
      }, (errorMsg) => {
        setAppError("Error regenerating quiz: " + errorMsg);
        setRegeneratingQuiz(false);
      });

    } catch (err) {
      setAppError("Error regenerating quiz: " + err.message);
      setRegeneratingQuiz(false);
    }
  };

  const processVideo = async (e) => {
    e.preventDefault();
    if (!youtubeUrl) return;
    setActiveVideo(null); // Clear previous content immediately
    setLoading(true);
    setAppError('');
    setQuizAnswers({});
    setQuizSubmitted(false);
    
    // Clear any previous interval if it exists (not used anymore but kept for safety)
    setAppError('');
    setQuizAnswers({});
    setQuizSubmitted(false);
    setChatMessages([]);
    setChatInput('');

    // Progressive status mapping
    const getStatusMessage = (status) => {
      switch(status) {
        case 'pending': return '⏳ Pending in queue...';
        case 'video_received': return '✓ Video received...';
        case 'fetching_transcript': return '✓ Video received\n⏳ Extracting transcript...';
        case 'generating_ai': return '✓ Video received\n✓ Transcript extracted\n⏳ Analyzing and Structuring Content with AI...';
        case 'creating_pdf': return '✓ Video received\n✓ Transcript extracted\n✓ AI Generation Complete\n⏳ Creating High-Quality PDFs...';
        case 'completed': return '✓ Complete!';
        default: return 'Processing...';
      }
    };

    try {
      const res = await fetch(`${API_BASE}/api/video/process`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ 
          youtube_url: youtubeUrl,
          difficulty: quizDifficulty,
          question_count: Number(quizCount)
        })
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to start video processing');
      }
      
      setStatusText(getStatusMessage('pending'));
      
      pollJob(data.job_id, (result) => {
        setActiveVideo(result);
        setYoutubeUrl('');
        fetchHistory(); // Refresh sidebar list
        setActiveTab('summary');
        setLoading(false);
      }, (errorMsg) => {
        setAppError(errorMsg);
        setLoading(false);
      }, (status) => {
        setStatusText(getStatusMessage(status));
      });

    } catch (err) {
      setAppError(err.message);
      setLoading(false);
    }
  };

  const handleDownload = async (downloadId, fileType) => {
    try {
      const response = await fetch(`${API_BASE}/api/downloads/${downloadId}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (!response.ok) throw new Error('File download failed');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${fileType}_video.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      alert(err.message);
    }
  };

  const selectHistoryVideo = (video) => {
    setActiveVideo(video);
    setQuizAnswers({});
    setQuizSubmitted(false);
    setActiveTab('summary');
    setChatMessages([]);
    setChatInput('');
    setIsChatOpen(false);
  };

  const handleSendChatMessage = async (e) => {
    e.preventDefault();
    if (!chatInput.trim() || !activeVideo) return;

    const question = chatInput.trim();
    const userMsg = { role: 'user', content: question };
    setChatMessages(prev => [...prev, userMsg]);
    setChatInput('');
    setChatLoading(true);

    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          video_id: String(activeVideo.video_id),
          question: question
        })
      });

      if (!response.ok) {
        throw new Error('Failed to get response');
      }

      const data = await response.json();
      setChatMessages(prev => [...prev, { role: 'assistant', content: data.answer, source: data.source }]);
    } catch (err) {
      setChatMessages(prev => [...prev, { role: 'assistant', content: "Sorry, I couldn't process that — please try again." }]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleSelectOption = (qIndex, option) => {
    if (quizSubmitted) return;
    setQuizAnswers({ ...quizAnswers, [qIndex]: option });
  };

  const submitQuiz = () => {
    setQuizSubmitted(true);
  };

  const getScore = () => {
    if (!activeVideo || !activeVideo.quiz) return 0;
    let score = 0;
    activeVideo.quiz.forEach((q, idx) => {
      if (quizAnswers[idx] === q.answer) {
        score++;
      }
    });
    return score;
  };

  if (!token) {
    // Elegant login / signup dashboard container
    return (
      <div className="container d-flex justify-content-center align-items-center min-vh-100">
        <div className="premium-card glass-effect col-md-5 p-5">
          <div className="text-center mb-4">
            <h2 className="fw-bold tracking-tight text-white mb-1">
              <i className="bi bi-youtube text-danger me-2"></i>Irtiqaa Youtube
            </h2>
            <p className="text-light small">Convert YouTube transcripts to custom study documents</p>
          </div>
          
          {authError && <div className="alert alert-danger py-2 small">{authError}</div>}

          <form onSubmit={handleAuthSubmit}>
            {!isLogin && (
              <div className="mb-3">
                <label className="form-label small text-light">Full Name</label>
                <input
                  type="text"
                  className="form-control cyber-input"
                  placeholder="Enter name"
                  value={authForm.name}
                  onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
                  required
                />
              </div>
            )}
            <div className="mb-3">
              <label className="form-label small text-light">Email Address</label>
              <input
                type="email"
                className="form-control cyber-input"
                placeholder="name@domain.com"
                value={authForm.email}
                onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
                required
              />
            </div>
            <div className="mb-4">
              <label className="form-label small text-light">Password</label>
              <input
                type="password"
                className="form-control cyber-input"
                placeholder="••••••••"
                pattern={!isLogin ? "(?=.*\\d)(?=.*[a-z])(?=.*[A-Z])(?=.*[!@#$%^&*()_+}{\":?><,./;'\[\]\\]).{8,}" : undefined}
                title={!isLogin ? "Must contain at least one number and one uppercase and lowercase letter, one special character, and at least 8 or more characters" : undefined}
                value={authForm.password}
                onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
                required
              />
            </div>
            <button type="submit" className="btn btn-neon w-100 py-2.5 mb-3">
              {isLogin ? 'Sign In' : 'Create Account'}
            </button>
            <div className="d-flex justify-content-center mb-3">
               <GoogleLogin
                  onSuccess={handleGoogleSuccess}
                  onError={() => setAuthError('Google Login Failed')}
                  theme="filled_black"
                  text={isLogin ? 'signin_with' : 'signup_with'}
                  shape="rectangular"
               />
            </div>
          </form>

          <div className="text-center">
            <span className="text-light small">
              {isLogin ? "Don't have an account? " : "Already have an account? "}
              <span
                onClick={() => {
                  setIsLogin(!isLogin);
                  setAuthError('');
                }}
                className="text-danger cursor-pointer fw-semibold text-decoration-underline"
                style={{ cursor: 'pointer' }}
              >
                {isLogin ? 'Sign Up' : 'Log In'}
              </span>
            </span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="container-fluid">
      <div className="row">
        {/* Sidebar History Panel */}
        {sidebarOpen && (
        <div className="sidebar-wrapper p-4 d-flex flex-column justify-content-between" style={{ width: `${sidebarWidth}px`, height: '100vh' }}>
          <div className={`sidebar-resizer ${isResizing ? 'is-resizing' : ''}`} onMouseDown={startResizing}></div>
          <div>
            <div className="d-flex align-items-center mb-4 ps-2 justify-content-between sidebar-content">
              <h4 className="fw-bold mb-0 text-white text-truncate">
                <i className="bi bi-youtube text-danger me-2 sidebar-icon"></i>Irtiqaa Youtube
              </h4>
            </div>

            <button onClick={() => { setActiveVideo(null); setYoutubeUrl(''); }} className="btn btn-danger w-100 mb-3 sidebar-content d-flex justify-content-center align-items-center">
              <i className="bi bi-plus-lg me-2"></i>New Video
            </button>
            
            <p className="text-uppercase small tracking-wider text-muted fw-bold ps-2 mb-2 sidebar-content">History</p>
            <div className="history-scroll-container" style={{ height: 'calc(100vh - 280px)' }}>
              {history.length === 0 ? (
                <p className="text-muted small ps-2 italic sidebar-content">No processed videos yet.</p>
              ) : (
                history.map((h) => (
                  <div key={h.video_id} className={`sidebar-item d-flex align-items-center justify-content-between p-2 mb-2 rounded cursor-pointer ${activeVideo?.video_id === h.video_id ? 'bg-secondary' : 'hover-bg-dark'}`}>
                    <div onClick={() => selectHistoryVideo(h)} className="d-flex align-items-center text-truncate flex-grow-1 text-light me-2">
                      <i className={`bi sidebar-icon ${h.is_pinned ? 'bi-pin-angle-fill text-warning' : 'bi-youtube text-danger'} me-2`}></i>
                      {editingVideoId === h.video_id ? (
                        <input
                          type="text"
                          className="form-control form-control-sm bg-dark text-light border-secondary ms-2"
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          onKeyDown={(e) => { if(e.key === 'Enter') submitRename(h.video_id); if(e.key === 'Escape') setEditingVideoId(null); }}
                          onBlur={() => submitRename(h.video_id)}
                          autoFocus
                          onClick={(e) => e.stopPropagation()}
                        />
                      ) : (
                        <span className="text-truncate small sidebar-content" title={h.title || h.youtube_url}>{h.title || h.youtube_url}</span>
                      )}
                    </div>
                    <div className="d-flex text-muted small sidebar-content">
                      <i className="bi bi-pencil-square ms-2 cursor-pointer hover-text-white fs-6" onClick={(e) => { e.stopPropagation(); setEditingVideoId(h.video_id); setEditTitle(h.title || h.youtube_url); }}></i>
                      <i className={`bi bi-pin ms-2 cursor-pointer fs-6 ${h.is_pinned ? 'text-warning' : 'hover-text-white'}`} onClick={(e) => { e.stopPropagation(); togglePin(h.video_id, h.is_pinned); }}></i>
                      <i className="bi bi-trash text-danger ms-2 cursor-pointer hover-text-white fs-6" onClick={(e) => { e.stopPropagation(); deleteVideo(h.video_id); }}></i>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="border-top border-secondary pt-3 mt-3 sidebar-content">
            <div className="d-flex justify-content-between align-items-center ps-2">
              <span className="text-light small text-truncate" style={{ maxWidth: '150px' }}>
                <i className="bi bi-person-circle me-2"></i>{user?.name}
              </span>
              <button onClick={logout} className="btn btn-sm btn-outline-danger">
                Logout
              </button>
            </div>
          </div>
        </div>
        )}

        {/* Dashboard Canvas */}
        <div className={`col-md-9 p-5 transition-all flex-grow-1`} style={{ minHeight: '100vh', backgroundColor: 'var(--bg-deep-void)' }}>

          {/* Top Video Submission URL Bar */}
          {!activeVideo && (
            <div className="premium-card glass-effect mb-4">
              <h5 className="fw-bold mb-3 text-danger">Process New Study Video</h5>
              <form onSubmit={processVideo} className="row g-2 mb-3">
                <div className="col-md-10">
                  <input
                    type="url"
                    className="form-control cyber-input"
                    placeholder="Paste YouTube Video URL with captions (e.g. https://www.youtube.com/watch?v=...)"
                    value={youtubeUrl}
                    onChange={(e) => setYoutubeUrl(e.target.value)}
                    disabled={loading}
                    required
                  />
                </div>
                <div className="col-md-2">
                  <button type="submit" className="btn btn-neon w-100 h-100" disabled={loading}>
                    {loading ? 'Processing' : 'Analyze'}
                  </button>
                </div>
              </form>

            {loading && (
              <div className="d-flex align-items-center mt-3 text-danger">
                <div className="spinner-border spinner-border-sm me-3" role="status"></div>
                <span className="small space-grotesk" style={{ whiteSpace: 'pre-line' }}>{statusText}</span>
              </div>
            )}

            {appError && (
              <div className="alert alert-danger mt-3 py-2 small d-flex align-items-center">
                <i className="bi bi-exclamation-triangle-fill me-2"></i>
                {appError}
              </div>
            )}
          </div>
          )}

          {/* Core Content View */}
          {activeVideo ? (
            <div>
              {/* Tab Navigation */}
              <div className="d-flex justify-content-between align-items-center mb-3">
                <ul className="nav custom-nav-tabs">
                  <li className="nav-item">
                    <span
                      onClick={() => setActiveTab('summary')}
                      className={`nav-link custom-nav-link ${activeTab === 'summary' ? 'active' : ''}`}
                    >
                      <i className="bi bi-file-text me-2"></i>Summary
                    </span>
                  </li>
                  <li className="nav-item">
                    <span
                      onClick={() => setActiveTab('notes')}
                      className={`nav-link custom-nav-link ${activeTab === 'notes' ? 'active' : ''}`}
                    >
                      <i className="bi bi-journal-text me-2"></i>Study Notes
                    </span>
                  </li>
                  <li className="nav-item">
                    <span
                      onClick={() => setActiveTab('quiz')}
                      className={`nav-link custom-nav-link ${activeTab === 'quiz' ? 'active' : ''}`}
                    >
                      <i className="bi bi-question-square me-2"></i>Practice Quiz
                    </span>
                  </li>
                  <li className="nav-item">
                    <span
                      onClick={() => setActiveTab('downloads')}
                      className={`nav-link custom-nav-link ${activeTab === 'downloads' ? 'active' : ''}`}
                    >
                      <i className="bi bi-cloud-arrow-down me-2"></i>Downloads
                    </span>
                  </li>
                </ul>
                <div className="d-flex align-items-center">
                  <a
                    href={activeVideo.youtube_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-sm btn-outline-danger"
                  >
                    <i className="bi bi-box-arrow-up-right me-1"></i>Watch Source
                  </a>
                </div>
              </div>

              {/* Summary Canvas Tab */}
              {activeTab === 'summary' && (
                <div className="premium-card">
                  <div className="mb-4">
                    <h5 className="fw-bold text-white mb-2">Executive Summary</h5>
                    <div className="p-3 rounded glass-effect border border-danger" style={{ borderLeftWidth: '4px' }}>
                      <p className="mb-0 text-light">{activeVideo.summary?.tldr}</p>
                    </div>
                  </div>

                  <div className="row">
                    <div className="col-md-6 mb-3">
                      <h6 className="fw-bold text-white mb-3">Key Bullet Points</h6>
                      <ul className="list-group list-group-flush">
                        {activeVideo.summary?.bullet_points?.map((pt, i) => (
                          <li key={i} className="list-group-item bg-dark text-light border-secondary small py-2 px-1">
                            <i className="bi bi-chevron-right text-danger me-2"></i>{pt}
                          </li>
                        ))}
                      </ul>
                    </div>
                    
                    <div className="col-md-6 mb-3">
                      <h6 className="fw-bold text-white mb-3">Core Highlights</h6>
                      <ul className="list-group list-group-flush">
                        {activeVideo.summary?.key_points?.map((kp, i) => (
                          <li key={i} className="list-group-item bg-dark text-light border-secondary small py-2 px-1">
                            <i className="bi bi-pin-fill text-warning me-2"></i>{kp}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              )}

              {/* Study Notes Tab */}
              {activeTab === 'notes' && (
                <div className="premium-card">
                  <h5 className="fw-bold text-white mb-4">Structured Study Notes</h5>
                  <div className="accordion" id="notesAccordion">
                    {activeVideo.notes?.sections?.map((section, idx) => (
                      <div className="accordion-item bg-transparent border-secondary mb-3" key={idx}>
                        <h2 className="accordion-header">
                          <button
                            className="accordion-button bg-dark text-danger border-secondary collapsed"
                            type="button"
                            data-bs-toggle="collapse"
                            data-bs-target={`#collapseNote${idx}`}
                            aria-expanded="false"
                            aria-controls={`collapseNote${idx}`}
                          >
                            <i className="bi bi-bookmark-fill me-2"></i>
                            {section.title || `Section ${idx + 1}`}
                          </button>
                        </h2>
                        <div
                          id={`collapseNote${idx}`}
                          className="accordion-collapse collapse"
                          data-bs-parent="#notesAccordion"
                        >
                          <div className="accordion-body bg-transparent text-light border-top border-secondary py-3">
                            <ul className="list-group list-group-flush">
                              {section.content?.map((bullet, bIdx) => (
                                <li key={bIdx} className="list-group-item bg-dark text-light border-secondary py-2">
                                  <i className="bi bi-record-circle text-danger me-3"></i>{bullet}
                                </li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Interactive Quiz Tab */}
              {activeTab === 'quiz' && (
                <div className="premium-card">
                  <div className="d-flex justify-content-between align-items-center mb-4">
                    <h5 className="fw-bold text-white mb-0">Practice Quiz Evaluation</h5>
                    {quizSubmitted && (
                      <span className="badge bg-danger p-2.5 fs-6 space-grotesk">
                        Score: {getScore()} / {activeVideo.quiz?.length}
                      </span>
                    )}
                  </div>

                  <div className="d-flex align-items-center gap-3 mb-4 p-3 border border-secondary rounded bg-dark">
                     <span className="text-light small fw-bold"><i className="bi bi-gear-fill me-2"></i>Configure Future Quizzes:</span>
                     <select className="form-select form-select-sm cyber-input w-auto" value={quizDifficulty} onChange={(e) => setQuizDifficulty(e.target.value)} disabled={loading}>
                       <option value="Easy">Easy</option>
                       <option value="Medium">Medium</option>
                       <option value="Hard">Hard</option>
                     </select>
                     <input 
                       type="number" 
                       min="1" 
                       max="100" 
                       className="form-control form-control-sm cyber-input w-auto" 
                       value={quizCount} 
                       onChange={(e) => {
                         let val = e.target.value.replace(/\D/g, '');
                         if (val === '') {
                           setQuizCount('');
                           return;
                         }
                         const num = parseInt(val, 10);
                         if (num > 100) {
                           setQuizCount('100');
                         } else if (num === 0) {
                           setQuizCount('');
                         } else {
                           setQuizCount(String(num));
                         }
                       }}
                       onBlur={(e) => {
                         if (!quizCount || parseInt(quizCount) < 1) {
                           setQuizCount('5');
                         }
                       }}
                       disabled={loading || regeneratingQuiz} 
                       title="Number of Questions (1-100)"
                     />
                     <span className="text-muted small">questions</span>
                     <button onClick={handleRegenerateQuiz} disabled={regeneratingQuiz || loading} className="btn btn-sm btn-neon ms-auto">
                       {regeneratingQuiz ? <span className="spinner-border spinner-border-sm"></span> : "Regenerate Quiz"}
                     </button>
                  </div>

                  {activeVideo.quiz?.map((q, idx) => (
                    <div className="mcq-card" key={idx}>
                      <p className="fw-semibold text-white mb-3">{idx + 1}. {q.question}</p>
                      <div className="row g-2">
                        {q.options?.map((opt, oIdx) => {
                          const isSelected = quizAnswers[idx] === opt;
                          const isCorrect = opt === q.answer;
                          
                          let optionClass = '';
                          if (quizSubmitted) {
                            if (isCorrect) optionClass = 'correct';
                            else if (isSelected) optionClass = 'incorrect';
                          } else if (isSelected) {
                            optionClass = 'selected';
                          }

                          return (
                            <div className="col-md-6" key={oIdx}>
                              <div
                                onClick={() => handleSelectOption(idx, opt)}
                                className={`mcq-option ${optionClass}`}
                              >
                                <div className="d-flex justify-content-between align-items-center">
                                  <span>{opt}</span>
                                  {quizSubmitted && isCorrect && <i className="bi bi-check-circle-fill text-success"></i>}
                                  {quizSubmitted && isSelected && !isCorrect && <i className="bi bi-x-circle-fill text-danger"></i>}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ))}

                  {!quizSubmitted ? (
                    <button
                      onClick={submitQuiz}
                      className="btn btn-neon py-2.5 mt-3 w-100"
                      disabled={Object.keys(quizAnswers).length < activeVideo.quiz?.length}
                    >
                      Submit & Score Quiz
                    </button>
                  ) : (
                    <button
                      onClick={() => {
                        setQuizAnswers({});
                        setQuizSubmitted(false);
                      }}
                      className="btn btn-neon py-2.5 mt-3 w-100"
                    >
                      Reset Quiz
                    </button>
                  )}
                </div>
              )}

              {/* Downloads Tab */}
              {activeTab === 'downloads' && (
                <div className="premium-card">
                  <h5 className="fw-bold text-white mb-4">Export Study Material</h5>
                  <div className="row g-3">
                    {activeVideo.downloads?.map((dl) => (
                      <div className="col-md-4" key={dl.download_id}>
                        <div className="premium-card text-center p-4 h-100 d-flex flex-column justify-content-between align-items-center">
                          <div className="mb-3">
                            <i className="bi bi-file-earmark-pdf-fill text-danger" style={{ fontSize: '3rem' }}></i>
                          </div>
                          <h6 className="fw-bold text-white text-capitalize">{dl.file_type} PDF</h6>
                          <p className="text-muted small">Download locally generated document</p>
                          <button
                            onClick={() => handleDownload(dl.download_id, dl.file_type)}
                            className="btn btn-sm btn-neon mt-2 w-100"
                          >
                            <i className="bi bi-download me-2"></i>Download
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              
            </div>
          ) : (
            <div className="d-flex flex-column justify-content-center align-items-center py-5">
              <i className="bi bi-search text-muted mb-3" style={{ fontSize: '4rem' }}></i>
              <h5 className="text-muted">Enter a YouTube URL above to generate your learning vault</h5>
            </div>
          )}
        </div>
      </div>

      {/* Floating Chatbot Widget (Only shown when activeVideo exists) */}
      {activeVideo && (
        <div style={{ position: 'fixed', bottom: '16px', right: '16px', zIndex: 1050 }}>
          {isChatOpen ? (
            <div 
              className="card border-secondary shadow-lg" 
              style={{ 
                width: '340px', 
                height: '460px', 
                borderRadius: '16px', 
                overflow: 'hidden', 
                display: 'flex', 
                flexDirection: 'column',
                backgroundColor: '#121212',
                border: '1px solid rgba(220, 53, 69, 0.3)'
              }}
            >
              {/* Header */}
              <div 
                className="p-3 text-white d-flex align-items-center justify-content-between"
                style={{ 
                  background: 'linear-gradient(135deg, #070707, #212529)',
                  borderBottom: '1px solid rgba(220, 53, 69, 0.4)'
                }}
              >
                <div className="d-flex align-items-center gap-2">
                  <div 
                    className="bg-dark rounded-circle d-flex align-items-center justify-content-center border border-danger"
                    style={{ width: '36px', height: '36px', overflow: 'hidden' }}
                  >
                    <i className="bi bi-robot text-danger fs-5"></i>
                  </div>
                  <div>
                    <h6 className="mb-0 fw-bold text-white small">Irtiqaa Video Tutor</h6>
                    <span className="small text-muted" style={{ fontSize: '0.7rem' }}>We are online!</span>
                  </div>
                </div>
                <button 
                  className="btn btn-link text-muted hover-text-white p-0" 
                  onClick={() => setIsChatOpen(false)}
                >
                  <i className="bi bi-chevron-down fs-5"></i>
                </button>
              </div>

              {/* Chat Message Window */}
              <div 
                className="flex-grow-1 p-3 overflow-y-auto d-flex flex-column gap-2" 
                style={{ backgroundColor: '#070707' }}
              >
                {chatMessages.length === 0 ? (
                  <div className="my-auto text-center px-3">
                    <p className="text-muted small mb-0">Ask me any question about the video's content! I'm here to help you study. 📚</p>
                  </div>
                ) : (
                  chatMessages.map((msg, index) => (
                    <div 
                      key={index} 
                      className={`d-flex ${msg.role === 'user' ? 'justify-content-end' : 'justify-content-start'}`}
                    >
                      <div 
                        className={`p-2.5 rounded-3 ${
                          msg.role === 'user' 
                            ? 'bg-danger text-white' 
                            : 'bg-dark text-light border border-secondary'
                        }`}
                        style={{ 
                          maxWidth: '80%', 
                          fontSize: '0.82rem', 
                          borderRadius: msg.role === 'user' ? '14px 14px 2px 14px' : '14px 14px 14px 2px',
                          borderColor: msg.role === 'user' ? 'none' : 'rgba(255, 255, 255, 0.08)'
                        }}
                      >
                        <p className="mb-1" style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</p>
                        {msg.source && (
                          <div className="text-end" style={{ fontSize: '0.62rem', opacity: 0.4 }}>
                            Source: {msg.source === 'adal' ? 'AdaL SDK' : 'Gemini Fallback'}
                          </div>
                        )}
                      </div>
                    </div>
                  ))
                )}
                {chatLoading && (
                  <div className="d-flex justify-content-start">
                    <div 
                      className="bg-dark p-2.5 rounded-3 border border-secondary text-light d-flex align-items-center gap-2"
                      style={{ maxWidth: '80%', fontSize: '0.82rem', borderRadius: '14px 14px 14px 2px', borderColor: 'rgba(255, 255, 255, 0.08)' }}
                    >
                      <div className="spinner-border spinner-border-sm text-danger" role="status"></div>
                      <span className="text-muted">Tutor is thinking...</span>
                    </div>
                  </div>
                )}
              </div>

              {/* Chat Input Bar */}
              <form onSubmit={handleSendChatMessage} className="p-3 bg-dark border-top border-secondary d-flex gap-2 align-items-center">
                <input
                  type="text"
                  className="form-control form-control-sm border-secondary bg-black text-light rounded-pill px-3"
                  placeholder="Enter your message..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  disabled={chatLoading}
                  style={{ outline: 'none', boxShadow: 'none', fontSize: '0.82rem' }}
                />
                <button 
                  type="submit" 
                  className="btn btn-danger btn-sm rounded-circle d-flex align-items-center justify-content-center"
                  disabled={chatLoading || !chatInput.trim()}
                  style={{ width: '32px', height: '32px' }}
                >
                  <i className="bi bi-send-fill text-white small"></i>
                </button>
              </form>
            </div>
          ) : (
            <button 
              className="btn btn-danger shadow-lg rounded-circle d-flex align-items-center justify-content-center border-0"
              style={{ 
                width: '50px', 
                height: '50px', 
                background: 'linear-gradient(135deg, #c31432, #240b36)',
                boxShadow: '0 0 15px rgba(220, 53, 69, 0.4)'
              }}
              onClick={() => setIsChatOpen(true)}
            >
              <i className="bi bi-chat-dots-fill text-white fs-4"></i>
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default App;
