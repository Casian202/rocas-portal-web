import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/api/apiClient';
import { useWebSocket } from '@/lib/WebSocketContext';
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { useNavigate, useLocation } from "react-router-dom";
import { createPageUrl } from "@/utils";
import {
  Droplets, X, Send, MessageCircle, ArrowLeft, Loader2,
  HelpCircle, Ticket, Users, AppWindow, ChevronRight,
  CheckCircle2, Sparkles, Minimize2, Maximize2, LogOut, Plus
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";

// Z-index hierarchy:
// Layout navbar: z-50 (sticky)
// AI FAB button: z-[60] (above navbar)
// AI chat desktop/tablet: z-[60] (above navbar)
// AI chat mobile fullscreen: z-[100] (above everything)

// Device type detection hook
// mobile: <768px (matches Tailwind md: and Layout navbar breakpoint)
// tablet: 768-1024px
// desktop: >=1024px
function useDeviceType() {
  const getDevice = () => {
    if (typeof window === 'undefined') return 'desktop';
    const w = window.innerWidth;
    if (w < 768) return 'mobile';
    if (w < 1024) return 'tablet';
    return 'desktop';
  };
  const [device, setDevice] = useState(getDevice);
  const [isLandscape, setIsLandscape] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth > window.innerHeight : false
  );
  useEffect(() => {
    const onResize = () => {
      setDevice(getDevice());
      setIsLandscape(window.innerWidth > window.innerHeight);
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  return { device, isLandscape };
}

// Chat phases
const PHASE = {
  MENU: 'menu',           // Initial menu
  APP_SELECT: 'app_select',  // Select application
  APP_MODULE: 'app_module',  // Select module within app
  TICKET_HELP: 'ticket_help', // Ticket creation guidance
  FREE_CHAT: 'free_chat',   // Free conversation with AI
  CHATTING: 'chatting',     // Active chat with AI
};

export default function AIChatWidget() {
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  const { on } = useWebSocket();
  
  const [isOpen, setIsOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [phase, setPhase] = useState(PHASE.MENU);
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [selectedApp, setSelectedApp] = useState(null);
  const [selectedModule, setSelectedModule] = useState(null);
  const [sessionType, setSessionType] = useState('general');
  const [ticketCreated, setTicketCreated] = useState(null);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [quota, setQuota] = useState(null); // { remaining, messages_used, current_limit, can_extend, extended }
  const [quotaExceeded, setQuotaExceeded] = useState(false);
  const [isExtending, setIsExtending] = useState(false);
  // Track whether a ticket proposal card has already been shown in this session
  // so that if the user types "da" in chat we auto-confirm instead of showing a second card
  const proposalShownRef = useRef(false);
  
  const scrollBodyRef = useRef(null);
  // Scroll UX 2026-10-21: „stick to bottom" — auto-scroll DOAR dacă utilizatorul
  // e aproape de fundal; dacă a derulat în sus (citește istoricul), nu îl tragem jos.
  const stickToBottomRef = useRef(true);
  const inputRef = useRef(null);
  const { device, isLandscape } = useDeviceType();
  const isMobile = device === 'mobile';
  const isTablet = device === 'tablet';
  const isCompact = device !== 'desktop'; // mobile or tablet

  // Get current user
  const user = (() => {
    try {
      return JSON.parse(localStorage.getItem('admin_user') || '{}');
    } catch { return {}; }
  })();

  // Only show for logged-in users
  const hasAccess = !!user?.email;

  // Check if AI is enabled
  const { data: aiStatus } = useQuery({
    queryKey: ['ai-status'],
    queryFn: () => api.ai.getStatus(),
    refetchInterval: 60000,
    retry: 1,
  });

  useEffect(() => {
    setAiEnabled(aiStatus?.enabled ?? false);
  }, [aiStatus]);

  // Listen for AI feature toggle via WebSocket
  useEffect(() => {
    if (!on) return;
    const cleanup = on('ai.feature_toggle', (data) => {
      setAiEnabled(data.enabled);
      if (!data.enabled && isOpen) {
        setIsOpen(false);
        resetChat();
      }
    });
    return cleanup;
  }, [on, isOpen]);

  // Get enabled apps for chat
  const { data: enabledApps = [] } = useQuery({
    queryKey: ['ai-enabled-apps'],
    queryFn: () => api.ai.getEnabledApps(),
    enabled: aiEnabled && isOpen,
  });

  // Fetch quota when chat opens
  useEffect(() => {
    const fetchQuota = async () => {
      if (!user?.email || !isOpen) return;
      try {
        const q = await api.ai.getQuota(user.email);
        if (q && !q.error) {
          setQuota(q);
          setQuotaExceeded(q.remaining <= 0);
        }
      } catch (e) {
        console.error('Failed to fetch quota:', e);
      }
    };
    fetchQuota();
  }, [isOpen, user?.email]);

  // Scroll UX 2026-10-21:
  // - „stick to bottom": la mesaje noi derulăm jos DOAR dacă userul e aproape
  //   de fundal; nu îl trăgăm jos când citește istoricul (scroll sus).
  // - în timpul streaming-ului derulăm instant (nu `smooth`) — smooth la fiecare
  //   token aduna animații care se luptă între ele = senzația de „scroll naspa".
  const handleChatScroll = () => {
    const el = scrollBodyRef.current;
    if (!el) return;
    stickToBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  useEffect(() => {
    const el = scrollBodyRef.current;
    if (!el || !stickToBottomRef.current) return;
    el.scrollTop = el.scrollHeight;
  }, [messages]);

  // Focus input when chat opens
  useEffect(() => {
    if (isOpen && !isMinimized && phase === PHASE.CHATTING) {
      setTimeout(() => inputRef.current?.focus(), 100);
    }
  }, [isOpen, isMinimized, phase]);

  const resetChat = () => {
    setPhase(PHASE.MENU);
    setMessages([]);
    setInputValue('');
    setSessionId(null);
    setSelectedApp(null);
    setSelectedModule(null);
    setSessionType('general');
    setTicketCreated(null);
    setQuotaExceeded(false);
  };

  const addBotMessage = (text) => {
    setMessages(prev => [...prev, { role: 'assistant', content: text, timestamp: new Date().toISOString() }]);
  };

  const addUserMessage = (text) => {
    setMessages(prev => [...prev, { role: 'user', content: text, timestamp: new Date().toISOString() }]);
  };

  // ========== MENU HANDLERS ==========

  const handleMenuSelect = (option) => {
    switch (option) {
      case 'app_question':
        setPhase(PHASE.APP_SELECT);
        setSessionType('app_question');
        addBotMessage('La ce aplicatie ai nevoie de ajutor? Selecteaza din lista de mai jos:');
        break;
      case 'open_ticket':
        setPhase(PHASE.TICKET_HELP);
        setSessionType('ticket_help');
        addBotMessage('Te voi ajuta sa deschizi un tichet. Spune-mi ce problema ai sau ce solicitare ai.');
        setPhase(PHASE.CHATTING);
        startChat('ticket_help');
        break;
      case 'free_chat':
        setPhase(PHASE.FREE_CHAT);
        setSessionType('free_chat');
        addBotMessage('Sunt gata sa discutam! Poti sa ma intrebi orice despre aplicatiile din portal si functionalitatile lor.');
        setPhase(PHASE.CHATTING);
        startChat('free_chat');
        break;
    }
  };

  const handleAppSelect = (app) => {
    setSelectedApp(app);
    addUserMessage(`Am selectat: ${app.name}`);
    
    if (app.modules && app.modules.length > 0) {
      setPhase(PHASE.APP_MODULE);
      addBotMessage(`Aplicatia "${app.name}" are urmatoarele module. Selecteaza modulul despre care ai intrebari:`);
    } else {
      setPhase(PHASE.CHATTING);
      startChat('app_question', app.id);
    }
  };

  const handleModuleSelect = (mod) => {
    const modName = typeof mod === 'object' ? (mod.name || String(mod)) : mod;
    setSelectedModule(modName);
    addUserMessage(`Modul selectat: ${modName}`);
    setPhase(PHASE.CHATTING);
    startChat('app_question', selectedApp.id, modName);
  };

  const startChat = async (type, appId = null, moduleName = null) => {
    // Initialize session with a greeting from AI (streamed token-by-token)
    const botMsgId = Date.now();
    setMessages(prev => [...prev, { role: 'assistant', content: '', timestamp: new Date().toISOString(), _id: botMsgId, streaming: true }]);

    try {
      let fullResponse = '';
      let receivedAnyToken = false;

      for await (const event of api.ai.chatStream(user.email, {
        message: type === 'ticket_help' 
          ? 'Utilizatorul are o problema tehnica si vrea ajutor. Saluta-l scurt si intreaba-l ce problema are, pentru a putea sa il ajuti.'
          : type === 'free_chat'
          ? 'Utilizatorul doreste o conversatie libera despre aplicatiile din portal. Saluta-l si intreaba-l ce doreste sa afle.'
          : `Utilizatorul are o intrebare despre aplicatia${(moduleName || selectedModule) ? ` (modulul "${moduleName || selectedModule}")` : ''}. Saluta-l si intreaba-l.`,
        session_type: type,
        application_id: appId || selectedApp?.id,
        module_name: moduleName || selectedModule || undefined,
      })) {
        if (event.type === 'meta') {
          if (event.session_id) setSessionId(event.session_id);
          if (event.quota) {
            setQuota(prev => ({ ...prev, ...event.quota }));
            if (event.quota.remaining <= 0) setQuotaExceeded(true);
          }
        } else if (event.type === 'token') {
          receivedAnyToken = true;
          fullResponse += event.content;
          setMessages(prev => prev.map(m =>
            m._id === botMsgId ? { ...m, content: fullResponse } : m
          ));
        } else if (event.type === 'done') {
          if (event.session_id) setSessionId(event.session_id);
          const display = event.full_response || fullResponse;
          setMessages(prev => prev.map(m =>
            m._id === botMsgId ? { ...m, content: display, streaming: false } : m
          ));
          if (event.quota) {
            setQuota(prev => ({ ...prev, ...event.quota }));
            if (event.quota.remaining <= 0) setQuotaExceeded(true);
          }
        } else if (event.type === 'error') {
          if (event.status === 'quota_exceeded') {
            setQuota(prev => ({
              ...prev,
              remaining: 0,
              messages_used: event.messages_used,
              current_limit: event.current_limit,
              can_extend: event.can_extend
            }));
            setQuotaExceeded(true);
            setMessages(prev => prev.map(m =>
              m._id === botMsgId ? { ...m, content: event.error || 'Ai atins limita de mesaje pentru astazi.', streaming: false } : m
            ));
          } else {
            setMessages(prev => prev.map(m =>
              m._id === botMsgId ? { ...m, content: event.error || 'Scuze, am intampinat o problema.', streaming: false } : m
            ));
          }
          receivedAnyToken = true;
        }
      }

      if (!receivedAnyToken) {
        setMessages(prev => prev.map(m =>
          m._id === botMsgId ? { ...m, content: 'Scuze, nu am primit niciun raspuns. Incearca din nou.', streaming: false } : m
        ));
      }
    } catch (err) {
      console.error('AI chat init error:', err);
      setMessages(prev => prev.map(m =>
        m._id === botMsgId ? { ...m, content: 'Scuze, am intampinat o problema la conectarea cu AI. Incearca din nou.', streaming: false } : m
      ));
    }
  };

  // ========== SEND MESSAGE ==========

  const handleSendMessage = async () => {
    const msg = inputValue.trim();
    if (!msg || isLoading || quotaExceeded) return;

    addUserMessage(msg);
    setInputValue('');
    setIsLoading(true);

    // Add an empty bot message that we'll fill in as tokens arrive
    const botMsgId = Date.now();
    setMessages(prev => [...prev, { role: 'assistant', content: '', timestamp: new Date().toISOString(), _id: botMsgId, streaming: true }]);

    try {
      let fullResponse = '';
      let receivedAnyToken = false;

      for await (const event of api.ai.chatStream(user.email, {
        message: msg,
        session_id: sessionId,
        session_type: sessionType,
        application_id: selectedApp?.id,
        module_name: selectedModule || undefined,
      })) {
        if (event.type === 'meta') {
          if (event.session_id && !sessionId) {
            setSessionId(event.session_id);
          }
          if (event.quota) {
            setQuota(prev => ({ ...prev, ...event.quota }));
            if (event.quota.remaining <= 0) setQuotaExceeded(true);
          }
        } else if (event.type === 'token') {
          receivedAnyToken = true;
          fullResponse += event.content;
          // Update the streaming bot message in place
          setMessages(prev => prev.map(m =>
            m._id === botMsgId ? { ...m, content: fullResponse } : m
          ));
        } else if (event.type === 'done') {
          if (event.session_id && !sessionId) {
            setSessionId(event.session_id);
          }
          // Finalize: strip ticket block from display, mark as not streaming
          const display = event.full_response || fullResponse;
          setMessages(prev => prev.map(m =>
            m._id === botMsgId ? { ...m, content: display, streaming: false } : m
          ));
          if (event.quota) {
            setQuota(prev => ({ ...prev, ...event.quota }));
            if (event.quota.remaining <= 0) setQuotaExceeded(true);
          }
          if (event.ticket_data) {
            if (proposalShownRef.current) {
              handleConfirmTicket(event.ticket_data);
            } else {
              handleTicketProposal(event.ticket_data);
            }
          }
        } else if (event.type === 'error') {
          if (event.status === 'quota_exceeded') {
            setQuota(prev => ({
              ...prev,
              remaining: 0,
              messages_used: event.messages_used,
              current_limit: event.current_limit,
              can_extend: event.can_extend
            }));
            setQuotaExceeded(true);
            setMessages(prev => prev.map(m =>
              m._id === botMsgId ? { ...m, content: event.error || 'Ai atins limita de mesaje pentru astazi.', streaming: false } : m
            ));
          } else {
            setMessages(prev => prev.map(m =>
              m._id === botMsgId ? { ...m, content: event.error || 'Scuze, am intampinat o eroare.', streaming: false } : m
            ));
          }
          receivedAnyToken = true; // prevent fallback message below
        }
      }

      if (!receivedAnyToken) {
        setMessages(prev => prev.map(m =>
          m._id === botMsgId ? { ...m, content: 'Scuze, nu am primit niciun raspuns. Incearca din nou.', streaming: false } : m
        ));
      }
    } catch (err) {
      console.error('AI chat stream error:', err);
      setMessages(prev => prev.map(m =>
        m._id === botMsgId ? { ...m, content: 'Scuze, am intampinat o eroare la conectarea cu AI. Incearca din nou.', streaming: false } : m
      ));
    } finally {
      setIsLoading(false);
    }
  };

  // ========== EXTEND QUOTA ==========

  const handleExtendQuota = async () => {
    if (isExtending) return;
    setIsExtending(true);
    try {
      const result = await api.ai.extendQuota(user.email);
      if (result?.success) {
        setQuota(prev => ({
          ...prev,
          remaining: result.remaining,
          messages_used: result.messages_used,
          current_limit: result.current_limit,
          extended: true,
          can_extend: false
        }));
        setQuotaExceeded(result.remaining <= 0);
        addBotMessage(`✅ ${result.message} Mai ai ${result.remaining} mesaje disponibile.`);
      } else {
        addBotMessage(result?.error || 'Nu s-a putut prelungi limita.');
      }
    } catch (err) {
      console.error('Extend quota error:', err);
      addBotMessage('Eroare la prelungirea limitei. Incearca din nou.');
    } finally {
      setIsExtending(false);
    }
  };

  // ========== TICKET CREATION ==========

  const handleTicketProposal = (ticketData) => {
    proposalShownRef.current = true;
    // Show ticket creation confirmation in messages
    setMessages(prev => [...prev, {
      role: 'system',
      type: 'ticket_proposal',
      content: ticketData,
      timestamp: new Date().toISOString(),
    }]);
  };

  // Marks the most-recent ticket_proposal message as resolved so its buttons disappear
  const resolveProposalMessage = (resolution) => {
    setMessages(prev => {
      const idx = [...prev].reverse().findIndex(m => m.type === 'ticket_proposal' && !m.resolution);
      if (idx === -1) return prev;
      const realIdx = prev.length - 1 - idx;
      const updated = [...prev];
      updated[realIdx] = { ...updated[realIdx], resolution };
      return updated;
    });
  };

  const handleConfirmTicket = async (ticketData) => {
    setIsLoading(true);
    proposalShownRef.current = false;
    resolveProposalMessage('confirmed');
    try {
      const result = await api.ai.createTicket(user.email, {
        ...ticketData,
        application_id: selectedApp?.id,
        application_name: selectedApp?.name,
        session_id: sessionId,
      });

      if (result?.ticket_id) {
        setTicketCreated(result);
        addBotMessage(
          `✅ Tichetul a fost creat cu succes!\n\n` +
          `📋 **${result.title}**\n` +
          `ID: ${result.ticket_id}\n\n` +
          `Am adaugat si un rezumat al conversatiei in comentariile tichetului pentru agent.\n` +
          `Il poti vedea in sectiunea "Cererile mele".`
        );
        // Invalidate tickets queries
        queryClient.invalidateQueries({ queryKey: ['my-tickets'] });
        queryClient.invalidateQueries({ queryKey: ['admin-tickets'] });
        
        // Minimize chat after ticket creation
        setTimeout(() => {
          setIsMinimized(true);
        }, 4000);
      } else {
        resolveProposalMessage(null); // undo — let user try again
        addBotMessage('Scuze, nu am putut crea tichetul. Poti sa il deschizi manual din sectiunea aplicatiei.');
      }
    } catch (err) {
      console.error('Ticket creation error:', err);
      resolveProposalMessage(null); // undo — let user try again
      addBotMessage('Scuze, nu am putut crea tichetul. Poti sa il deschizi manual din sectiunea aplicatiei.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRejectTicket = () => {
    proposalShownRef.current = false;
    resolveProposalMessage('rejected');
    addBotMessage('Am inteles, nu voi crea tichetul. Mai pot sa te ajut cu altceva?');
  };

  // ========== CLOSE ==========

  const handleClose = () => {
    // Close UI immediately — don't wait for API
    const sid = sessionId;
    setIsOpen(false);
    resetChat();
    // Fire-and-forget session close
    if (sid) {
      api.ai.closeSession(sid).catch(() => {});
    }
  };

  // Don't render if AI is disabled or user has no access
  if (!aiEnabled || !hasAccess) return null;

  // Don't render on editor pages that ship their own chat ({{EDITOR_ROUTES}})
  const pathname = location.pathname || '';
    // overlap the OnlyOffice bottom toolbar (bottom-right collision).
  if (pathname.includes('CanvasEditor')) return null;

  return (
    <>
      {/* Chat Button - FAB */}
      <AnimatePresence>
        {(!isOpen || (isCompact && isMinimized)) && (
          <motion.button
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0, opacity: 0 }}
            onClick={() => { setIsOpen(true); setIsMinimized(false); }}
            className="fixed bottom-4 right-4 z-[60] w-14 h-14 bg-gradient-to-br from-blue-500 to-cyan-500 rounded-full shadow-lg hover:shadow-xl transition-all duration-300 flex items-center justify-center group hover:scale-110"
          >
            <Droplets className="w-6 h-6 text-white" />
            <span className="absolute -top-1 -right-1 w-4 h-4 bg-green-400 rounded-full border-2 border-white" />
            {/* Tooltip - desktop only */}
            {device === 'desktop' && (
              <span className="absolute right-full mr-3 bg-slate-800 text-white text-xs py-1 px-3 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap pointer-events-none">
                Asistent AI
              </span>
            )}
          </motion.button>
        )}
      </AnimatePresence>

      {/* Chat Window */}
      <AnimatePresence>
        {isOpen && !(isCompact && isMinimized) && (
          <motion.div
            initial={{ opacity: 0, y: isMobile ? 40 : 20, scale: isMobile ? 1 : 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: isMobile ? 40 : 20, scale: isMobile ? 1 : 0.95 }}
            transition={{ duration: 0.2 }}
            className={cn(
              "fixed bg-white flex flex-col overflow-hidden",
              isMobile
                ? "inset-0 z-[100]"
                : isTablet
                  ? isMinimized
                    ? "z-[60] bottom-6 right-6 w-72 h-14 rounded-2xl shadow-2xl border border-slate-200"
                    : cn(
                        "z-[100] bottom-4 right-4 rounded-2xl shadow-2xl border border-slate-200",
                        isLandscape
                          ? "w-[420px] h-[85vh] max-h-[85vh]"
                          : "w-[380px] h-[65vh] max-h-[65vh]"
                      )
                  : isMinimized
                    ? "z-[60] bottom-6 right-6 w-72 h-14 rounded-2xl shadow-2xl border border-slate-200"
                    : "z-[60] bottom-4 right-4 lg:bottom-6 lg:right-6 w-[min(400px,calc(100vw-2rem))] h-[min(600px,80vh)] rounded-2xl shadow-2xl border border-slate-200"
            )}
          >
            {/* Header - Mobile/tablet: taller with bigger touch targets */}
            <div className={cn(
              "flex items-center justify-between bg-gradient-to-r from-blue-500 to-cyan-500 text-white flex-shrink-0",
              isMobile ? "px-3 py-3.5 safe-area-top" : isTablet ? "px-3 py-3" : "px-4 py-3"
            )}>
              <div className="flex items-center gap-2 min-w-0">
                {phase !== PHASE.MENU && !isMinimized && (
                  <button
                    onClick={(e) => { e.stopPropagation(); resetChat(); }}
                    className={cn(
                      "hover:bg-white/20 rounded-full transition-colors flex-shrink-0 flex items-center justify-center",
                      isCompact ? "p-2.5 -ml-1 min-w-[44px] min-h-[44px]" : "p-1.5 min-w-[36px] min-h-[36px]"
                    )}
                  >
                    <ArrowLeft className={isCompact ? "w-5 h-5" : "w-4 h-4"} />
                  </button>
                )}
                <Droplets className={isCompact ? "w-6 h-6 flex-shrink-0" : "w-5 h-5"} />
                <span className={cn("font-semibold truncate", isCompact ? "text-base" : "text-sm")}>Asistent AI</span>
                {sessionType !== 'general' && !isMinimized && device === 'desktop' && (
                  <Badge className="bg-white/20 text-white border-white/30 text-[10px]">
                    {sessionType === 'ticket_help' ? 'Tichet' : 
                     sessionType === 'free_chat' ? 'Chat liber' : 'Aplicatie'}
                  </Badge>
                )}
              </div>
              <div className="flex items-center flex-shrink-0 gap-1">
                {/* Minimize - desktop/tablet only */}
                {!isMobile && (
                  <button
                    onClick={() => setIsMinimized(!isMinimized)}
                    className={cn(
                      "hover:bg-white/20 rounded-full transition-colors flex items-center justify-center",
                      isTablet ? "p-2 min-w-[40px] min-h-[40px]" : "p-1.5 min-w-[36px] min-h-[36px]"
                    )}
                  >
                    {isMinimized ? <Maximize2 className="w-4 h-4" /> : <Minimize2 className="w-4 h-4" />}
                  </button>
                )}
                {/* Close button - bigger on mobile/tablet */}
                <button
                  onClick={(e) => { e.stopPropagation(); handleClose(); }}
                  className={cn(
                    "hover:bg-white/20 rounded-full transition-colors flex items-center justify-center",
                    isMobile ? "p-2.5 min-w-[44px] min-h-[44px]" : isTablet ? "p-2 min-w-[40px] min-h-[40px]" : "p-1.5 min-w-[36px] min-h-[36px]"
                  )}
                >
                  <X className={isCompact ? "w-5 h-5" : "w-4 h-4"} />
                </button>
              </div>
            </div>
            {/* Mobile/tablet session type badge - below header */}
            {isCompact && sessionType !== 'general' && !isMinimized && (
              <div className="px-3 py-1.5 bg-blue-50 border-b border-blue-100 flex items-center gap-2">
                <Badge className="bg-blue-100 text-blue-700 border-blue-200 text-xs">
                  {sessionType === 'ticket_help' ? 'Tichet' : 
                   sessionType === 'free_chat' ? 'Chat liber' : selectedApp?.name || 'Aplicatie'}
                </Badge>
                {selectedModule && (
                  <Badge className="bg-indigo-100 text-indigo-700 border-indigo-200 text-xs">
                    {selectedModule}
                  </Badge>
                )}
              </div>
            )}

            {/* Body */}
            {!isMinimized && (
              <>
                <div ref={scrollBodyRef} onScroll={handleChatScroll} className={cn(
                  "flex-1 overflow-y-auto space-y-3 chat-scroll",
                  isMobile ? "p-4 pb-2" : isTablet ? "p-4" : "p-3 sm:p-4"
                )}>
                  {/* Phase content with transitions */}
                  <AnimatePresence mode="wait">
                  {/* MENU Phase */}
                  {phase === PHASE.MENU && (
                    <motion.div
                      key="menu"
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: 10 }}
                      transition={{ duration: 0.15 }}
                    >
                    <div className="space-y-3">
                      <div className="bg-blue-50 rounded-xl p-4 border border-blue-100">
                        <div className="flex items-center gap-2 mb-2">
                          <Sparkles className="w-4 h-4 text-blue-500" />
                          <span className="font-semibold text-sm text-blue-800">Buna! Cu ce te pot ajuta?</span>
                        </div>
                        <p className="text-xs text-blue-600">
                          Selecteaza o optiune de mai jos pentru a incepe.
                        </p>
                      </div>

                      <MenuButton
                        icon={<HelpCircle className="w-5 h-5" />}
                        title="Intrebare despre o aplicatie"
                        description="Afla detalii despre o aplicatie din portal"
                        onClick={() => handleMenuSelect('app_question')}
                        color="blue"
                        isCompact={isCompact}
                      />
                      <MenuButton
                        icon={<Ticket className="w-5 h-5" />}
                        title="Deschide un tichet"
                        description="Te voi ghida sa deschizi un tichet de suport"
                        onClick={() => handleMenuSelect('open_ticket')}
                        color="green"
                        isCompact={isCompact}
                      />
                      <MenuButton
                        icon={<MessageCircle className="w-5 h-5" />}
                        title="Discuta cu agentul AI"
                        description="Conversatie libera despre aplicatii si functionalitati"
                        onClick={() => handleMenuSelect('free_chat')}
                        color="blue"
                        isCompact={isCompact}
                      />
                    </div>
                    </motion.div>
                  )}

                  {/* APP SELECT Phase */}
                  {phase === PHASE.APP_SELECT && (
                    <motion.div
                      key="app-select"
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: 10 }}
                      transition={{ duration: 0.15 }}
                    >
                    <div className="space-y-2">
                      {messages.map((msg, i) => (
                        <ChatBubble key={i} message={msg} />
                      ))}
                      <div className="space-y-1.5">
                        {enabledApps.map(app => (
                          <button
                            key={app.id}
                            onClick={() => handleAppSelect(app)}
                            className="w-full text-left p-3 rounded-lg border border-slate-200 hover:border-blue-300 hover:bg-blue-50 transition-all flex items-center justify-between group min-h-[44px]"
                          >
                            <div className="flex items-center gap-2">
                              <AppWindow className="w-4 h-4 text-slate-400 group-hover:text-blue-500" />
                              <span className="text-sm font-medium text-slate-700">{app.name}</span>
                            </div>
                            <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-blue-400" />
                          </button>
                        ))}
                        {enabledApps.length === 0 && (
                          <p className="text-sm text-slate-500 text-center py-4">
                            Nu exista aplicatii configurate pentru AI.
                          </p>
                        )}
                      </div>
                    </div>
                    </motion.div>
                  )}

                  {/* APP MODULE Phase */}
                  {phase === PHASE.APP_MODULE && (
                    <motion.div
                      key="app-module"
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: 10 }}
                      transition={{ duration: 0.15 }}
                    >
                    <div className="space-y-2">
                      {messages.map((msg, i) => (
                        <ChatBubble key={i} message={msg} />
                      ))}
                      <div className="space-y-1.5">
                        {selectedApp?.modules?.map((mod, idx) => {
                            const modName = typeof mod === 'object' ? (mod.name || String(mod)) : mod;
                            return (
                              <button
                                key={idx}
                                onClick={() => handleModuleSelect(mod)}
                                className="w-full text-left p-3 rounded-lg border border-slate-200 hover:border-indigo-300 hover:bg-indigo-50 transition-all flex items-center justify-between group min-h-[44px]"
                              >
                                <span className="text-sm font-medium text-slate-700">{modName}</span>
                                <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-indigo-400" />
                              </button>
                            );
                          })}
                        <button
                          onClick={() => {
                            addUserMessage('Intrebare generala despre aplicatie');
                            setPhase(PHASE.CHATTING);
                            startChat('app_question', selectedApp.id);
                          }}
                          className="w-full text-left p-3 rounded-lg border border-dashed border-slate-300 hover:border-blue-300 hover:bg-blue-50 transition-all text-sm text-slate-500 hover:text-blue-600 min-h-[44px]"
                        >
                          Intrebare generala (fara modul specific)
                        </button>
                      </div>
                    </div>
                    </motion.div>
                  )}

                  {/* CHATTING Phase */}
                  {phase === PHASE.CHATTING && (
                    <motion.div
                      key="chatting"
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: 10 }}
                      transition={{ duration: 0.15 }}
                    >
                    <div className="space-y-2">
                      {messages.map((msg, i) => (
                        <ChatBubble
                          key={i}
                          message={msg}
                          onConfirmTicket={handleConfirmTicket}
                          onRejectTicket={handleRejectTicket}
                        />
                      ))}
                      {isLoading && messages.length > 0 && !messages.some(m => m.streaming) && (
                        <div className="flex items-center gap-2 p-2">
                          <div className="w-7 h-7 rounded-full bg-blue-100 flex items-center justify-center flex-shrink-0">
                            <Droplets className="w-3.5 h-3.5 text-blue-500" />
                          </div>
                          <div className="flex items-center gap-1 text-slate-400">
                            <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                            <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                            <span className="w-2 h-2 bg-slate-300 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                          </div>
                        </div>
                      )}
                      {ticketCreated && (
                        <div className="bg-green-50 border border-green-200 rounded-lg p-3 text-center">
                          <CheckCircle2 className="w-8 h-8 text-green-500 mx-auto mb-2" />
                          <p className="text-sm font-medium text-green-700">Tichet creat cu succes!</p>
                          <button
                            onClick={() => navigate(createPageUrl('MyTickets'))}
                            className="text-xs text-green-600 underline mt-1 hover:text-green-800"
                          >
                            Vezi in Cererile mele →
                          </button>
                        </div>
                      )}
                      {/* end-of-list anchor */}
                      <div />
                    </div>
                    </motion.div>
                  )}
                  </AnimatePresence>
                </div>

                {/* Input Area */}
                {phase === PHASE.CHATTING && (
                  <div className={cn(
                    "border-t border-slate-100 flex-shrink-0",
                    isMobile ? "p-3 pb-4 safe-area-bottom" : isTablet ? "p-3" : "p-2 sm:p-3"
                  )}>
                    {/* Quota counter */}
                    {quota && (
                      <div className="flex items-center justify-between mb-1.5 px-1">
                        <span className={cn(
                          "font-medium",
                          isCompact ? "text-xs" : "text-[10px]",
                          quota.remaining <= 5 ? "text-red-500" : quota.remaining <= 10 ? "text-amber-500" : "text-slate-400"
                        )}>
                          {quota.remaining > 0 
                            ? `${quota.remaining}/${quota.current_limit} mesaje ramase`
                            : 'Fara mesaje ramase'
                          }
                        </span>
                        {quota.extended && (
                          <span className={cn("text-blue-400 font-medium", isCompact ? "text-xs" : "text-[10px]")}>+10 activ</span>
                        )}
                      </div>
                    )}

                    {/* Quota exceeded - extend or blocked */}
                    {quotaExceeded ? (
                      <div className="space-y-2">
                        {quota?.can_extend ? (
                          <div className={cn(
                            "bg-amber-50 border border-amber-200 rounded-xl text-center space-y-2",
                            isCompact ? "p-4" : "p-3"
                          )}>
                            <p className={cn("text-amber-700 font-medium", isCompact ? "text-sm" : "text-xs")}>
                              Ai atins limita de mesaje pentru astazi.
                            </p>
                            <p className={cn("text-amber-600", isCompact ? "text-xs" : "text-[10px]")}>
                              Poti solicita {quota?.extension_amount || 10} mesaje suplimentare (o singura data pe zi).
                            </p>
                            <Button
                              size={isCompact ? "default" : "sm"}
                              onClick={handleExtendQuota}
                              disabled={isExtending}
                              className={cn(
                                "bg-amber-500 hover:bg-amber-600 text-white gap-1",
                                isCompact ? "text-sm h-10 w-full" : "text-xs h-8"
                              )}
                            >
                              {isExtending ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : (
                                <Plus className="w-4 h-4" />
                              )}
                              Solicita +{quota?.extension_amount || 10} mesaje
                            </Button>
                          </div>
                        ) : (
                          <div className={cn(
                            "bg-slate-50 border border-slate-200 rounded-xl text-center",
                            isCompact ? "p-4" : "p-3"
                          )}>
                            <p className={cn("text-slate-500 font-medium", isCompact ? "text-sm" : "text-xs")}>
                              Ai epuizat toate mesajele pentru astazi.
                            </p>
                            <p className={cn("text-slate-400 mt-1", isCompact ? "text-xs" : "text-[10px]")}>
                              Limita se reseteaza maine.
                            </p>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <Input
                          ref={inputRef}
                          value={inputValue}
                          onChange={(e) => setInputValue(e.target.value)}
                          onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSendMessage()}
                          placeholder="Scrie un mesaj..."
                          autoCapitalize="sentences"
                          autoCorrect="on"
                          autoComplete="off"
                          className={cn(
                            "flex-1 border-slate-200",
                            isCompact ? "text-base h-11" : "text-sm h-9"
                          )}
                          disabled={isLoading}
                        />
                        <Button
                          size={isCompact ? "default" : "sm"}
                          onClick={handleSendMessage}
                          disabled={!inputValue.trim() || isLoading}
                          className={cn(
                            "bg-blue-500 hover:bg-blue-600 flex-shrink-0",
                            isMobile ? "px-4 h-11 w-11" : isTablet ? "px-3 h-11 w-11" : "px-3 h-9 w-9"
                          )}
                        >
                          <Send className={isCompact ? "w-5 h-5" : "w-4 h-4"} />
                        </Button>
                      </div>
                    )}
                    <button
                      onClick={handleClose}
                      className={cn(
                        "w-full mt-2 flex items-center justify-center gap-1.5 text-slate-400 hover:text-red-500 transition-colors rounded-lg hover:bg-red-50",
                        isCompact ? "text-sm py-3 min-h-[44px]" : "text-xs py-1.5"
                      )}
                    >
                      <LogOut className={isCompact ? "w-4 h-4" : "w-3.5 h-3.5"} />
                      Incheie sesiunea
                    </button>
                  </div>
                )}
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}

// ========== SUB-COMPONENTS ==========

function MenuButton({ icon, title, description, onClick, color = 'blue', isCompact = false }) {
  const colors = {
    blue: 'hover:border-blue-300 hover:bg-blue-50 text-blue-600',
    green: 'hover:border-green-300 hover:bg-green-50 text-green-600',
    cyan: 'hover:border-cyan-300 hover:bg-cyan-50 text-cyan-600',
  };

  return (
    <motion.button
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={cn(
        "w-full text-left p-3 rounded-xl border border-slate-200 transition-all",
        "flex items-center gap-3 group",
        isCompact && "min-h-[44px]",
        colors[color]
      )}
    >
      <div className={cn(
        "w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0",
        color === 'blue' && 'bg-blue-100',
        color === 'green' && 'bg-green-100',
        color === 'cyan' && 'bg-cyan-100',
      )}>
        {icon}
      </div>
      <div className="flex-1">
        <p className="text-sm font-semibold text-slate-800">{title}</p>
        <p className="text-xs text-slate-500">{description}</p>
      </div>
      <ChevronRight className="w-4 h-4 text-slate-300 group-hover:text-slate-500 flex-shrink-0" />
    </motion.button>
  );
}

function ChatBubble({ message, onConfirmTicket, onRejectTicket }) {
  if (message.type === 'ticket_proposal') {
    const data = message.content;
    const resolution = message.resolution; // 'confirmed' | 'rejected' | null
    return (
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-2">
        <div className="flex items-center gap-2 text-amber-700">
          <Ticket className="w-4 h-4" />
          <span className="text-xs font-semibold">Propunere tichet</span>
        </div>
        <div className="space-y-1 text-xs">
          <p><strong>Titlu:</strong> {data.title}</p>
          <p><strong>Descriere:</strong> {data.description}</p>
          <p><strong>Tip:</strong> {data.ticket_type}</p>
          <p><strong>Prioritate:</strong> {data.priority}</p>
        </div>
        {resolution === 'confirmed' ? (
          <p className="text-xs text-green-700 font-medium pt-1">✅ Tichet creat</p>
        ) : resolution === 'rejected' ? (
          <p className="text-xs text-slate-500 pt-1">— Anulat</p>
        ) : (
          <div className="flex gap-2 pt-1">
            <Button size="sm" className="bg-green-600 hover:bg-green-700 text-xs min-h-[44px] sm:h-7" onClick={() => onConfirmTicket?.(data)}>
              <CheckCircle2 className="w-3 h-3 mr-1" /> Creeaza tichet
            </Button>
            <Button size="sm" variant="outline" className="text-xs min-h-[44px] sm:h-7" onClick={() => onRejectTicket?.()}>
              Nu acum
            </Button>
          </div>
        )}
      </div>
    );
  }

  const isUser = message.role === 'user';
  return (
    <div className={cn("flex gap-2", isUser ? "justify-end" : "justify-start")}>
      {!isUser && (
        <div className="w-7 h-7 rounded-full bg-blue-100 flex items-center justify-center flex-shrink-0 mt-0.5">
          <Droplets className="w-3.5 h-3.5 text-blue-500" />
        </div>
      )}
      <div
        className={cn(
          "max-w-[80%] rounded-2xl px-3 py-2 text-sm",
          isUser
            ? "bg-blue-500 text-white rounded-br-md"
            : "bg-slate-100 text-slate-800 rounded-bl-md"
        )}
      >
        <p className="whitespace-pre-wrap leading-relaxed">
          {message.content}
          {message.streaming && (
            <span className="inline-block w-2 h-4 ml-0.5 bg-slate-500 animate-pulse align-middle" />
          )}
        </p>
      </div>
    </div>
  );
}
