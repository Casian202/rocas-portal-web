import React, {
  useState, useEffect, useRef, useCallback,
} from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { motion, AnimatePresence } from 'framer-motion';
import { HexColorPicker } from 'react-colorful';
import apiClient from '@/api/apiClient';
import { cn } from '@/lib/utils';
import { Input } from '@/components/ui/input';
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import {
  ArrowLeft, Save, Download, Undo2, Redo2, Trash2, ZoomIn, ZoomOut,
  Square, Circle, Triangle, Type, Image as ImageIcon, Minus, Pencil,
  AlignLeft, AlignCenter, AlignRight,
  Layers, ChevronUp, ChevronDown, Copy, Palette, Eye, Loader2,
  MoreHorizontal, FilePlus2, RotateCcw, Camera, Search, X,
  ChevronLeft, ChevronRight, ExternalLink, GripVertical, EyeOff,
  FileImage, FileType2, FileCode2, FileText, Upload,
  Grid3X3, Settings, Eraser, Star, Smile, Wand2, Check, Plus,
} from 'lucide-react';

/* helpers */
const canvasApi = {
  get:   (id)       => apiClient.get(`/api/canvas/projects/${id}`).then(r => r.data),
  save:  (id, body) => apiClient.put(`/api/canvas/projects/${id}`, body).then(r => r.data),
  thumb: (id, blob) => {
    const fd = new FormData();
    fd.append('file', blob, 'thumb.png');
    return apiClient.post(`/api/canvas/projects/${id}/thumbnail`, fd, { headers: { 'Content-Type': undefined } }).then(r => r.data);
  },
};

const FONT_FAMILIES = ['Arial','Helvetica','Times New Roman','Georgia','Courier New','Verdana','Trebuchet MS','Impact','Comic Sans MS','Palatino'];
const FONT_SIZES    = [10,12,14,16,18,20,24,28,32,36,48,60,72,96];
const DEFAULT_COLORS = ['#000000','#FFFFFF','#0891B2','#0E7490','#06B6D4','#22D3EE','#67E8F9','#0D9488','#14B8A6','#2DD4BF','#5EEAD4','#164E63','#1E40AF','#3B82F6','#F43F5E'];
const SECTIONS = [
  { id:'elements', icon:Square,    label:'Elemente' },
  { id:'text',     icon:Type,      label:'Text' },
  { id:'image',    icon:ImageIcon, label:'Imagini' },
  { id:'emoji',    icon:Smile,     label:'Emoji' },
  { id:'draw',     icon:Pencil,    label:'Desen' },
  { id:'layers',   icon:Layers,    label:'Straturi' },
  { id:'settings', icon:Settings,  label:'Setari' },
];

const EMOJI_CATEGORIES = {
  'Frecvente': ['\ud83d\ude00','\ud83d\ude03','\ud83d\ude04','\ud83d\ude01','\ud83d\ude05','\ud83d\ude02','\ud83e\udd23','\ud83d\ude0a','\ud83d\ude07','\ud83e\udd70','\ud83d\ude0d','\ud83d\ude18','\ud83d\ude17','\ud83d\ude42','\ud83e\udd17','\ud83e\udd29','\ud83e\udd73','\ud83d\ude10','\ud83d\ude44','\ud83d\ude0f','\ud83d\ude12','\ud83d\ude14','\ud83d\ude1f','\ud83d\ude41','\ud83d\ude23','\ud83d\ude29','\ud83e\udd7a','\ud83d\ude22','\ud83d\ude2d','\ud83d\ude24','\ud83d\ude20','\ud83d\ude21','\ud83e\udd2c','\ud83d\ude31','\ud83d\ude28','\ud83d\ude33','\ud83e\udd14','\ud83d\udcad','\ud83d\udcaf','\u2764\ufe0f','\ud83d\udd25','\u2728','\ud83c\udf89','\ud83d\udc4d','\ud83d\udc4e','\ud83d\udc4b','\ud83e\udd1d','\ud83d\udcaa','\ud83d\ude4f','\ud83e\udd1e','\ud83d\udc4f','\ud83e\udef6','\ud83d\udc95','\ud83c\udf1f','\ud83c\udf8a','\ud83c\udfb6','\u2b50','\ud83c\udf08','\u2600\ufe0f','\ud83c\udf19','\ud83d\udcab','\ud83c\udfaf','\ud83c\udfc6','\ud83d\udca1','\ud83d\ude80','\ud83d\udc8e','\ud83c\udf81','\ud83c\udf88','\ud83c\udf82'],
  'Natura': ['\ud83c\udf31','\ud83c\udf3f','\ud83c\udf40','\ud83c\udf43','\ud83c\udf3e','\ud83c\udf32','\ud83c\udf33','\ud83c\udf34','\ud83c\udf35','\ud83c\udf8b','\ud83c\udf3a','\ud83c\udf38','\ud83c\udf3c','\ud83c\udf3b','\ud83c\udf39','\ud83c\udf37','\ud83d\udc90','\ud83c\udf44','\ud83c\udf0a','\u2600\ufe0f','\ud83c\udf24\ufe0f','\u26c5','\ud83c\udf26\ufe0f','\ud83c\udf27\ufe0f','\u26c8\ufe0f','\ud83c\udf29\ufe0f','\ud83c\udf2a\ufe0f','\ud83c\udf2b\ufe0f','\ud83c\udf08','\ud83c\udf19','\u2b50','\ud83c\udf1f','\ud83d\udcab','\u2728','\u2601\ufe0f','\u2744\ufe0f','\ud83d\udd25','\ud83d\udca7','\ud83c\udf0e','\ud83c\udf0d','\ud83c\udf0f','\ud83c\udfd4\ufe0f','\ud83d\uddfb','\ud83c\udf0b','\ud83c\udf04','\ud83c\udf05','\ud83c\udf06','\ud83c\udf07','\ud83c\udf03','\ud83c\udf09','\ud83c\udf0c','\ud83c\udf20','\u26f0\ufe0f','\ud83c\udfde\ufe0f','\ud83c\udf01'],
  'Animale': ['\ud83d\udc36','\ud83d\udc31','\ud83d\udc2d','\ud83d\udc39','\ud83d\udc30','\ud83e\udd8a','\ud83d\udc3b','\ud83d\udc3c','\ud83d\udc28','\ud83d\udc2f','\ud83e\udd81','\ud83d\udc2e','\ud83d\udc37','\ud83d\udc38','\ud83d\udc35','\ud83d\ude48','\ud83d\ude49','\ud83d\ude4a','\ud83d\udc14','\ud83d\udc27','\ud83d\udc26','\ud83d\udc24','\ud83e\udd86','\ud83e\udd85','\ud83e\udd89','\ud83e\udd87','\ud83d\udc3a','\ud83d\udc17','\ud83d\udc34','\ud83e\udd84','\ud83d\udc1d','\ud83e\udd8b','\ud83d\udc0c','\ud83d\udc1e','\ud83d\udc1c','\ud83e\udd9f','\ud83e\udd97','\ud83d\udd77\ufe0f','\ud83e\udd82','\ud83d\udc22','\ud83d\udc0d','\ud83e\udd8e','\ud83d\udc19','\ud83e\udd91','\ud83e\udd90','\ud83e\udd80','\ud83d\udc21','\ud83d\udc20','\ud83d\udc1f','\ud83d\udc2c','\ud83d\udc33','\ud83d\udc0b','\ud83e\udd88','\ud83d\udc0a','\ud83d\udc3e','\ud83e\udd8c','\ud83d\udc13','\ud83e\udd83','\ud83e\udd9a','\ud83e\udd9c','\ud83e\udda2','\ud83e\udda9','\ud83d\udc07','\ud83e\udd9d','\ud83d\udc0f','\ud83d\udc11','\ud83d\udc10','\ud83e\udd9b','\ud83e\udd8f','\ud83d\udc18','\ud83d\udc2b','\ud83e\udd92','\ud83e\udd93','\ud83d\udc06','\ud83d\udc05','\ud83d\udc03','\ud83d\udc02','\ud83d\udc04','\ud83d\udc0e','\ud83d\udc16','\ud83e\uddac','\ud83e\udda3'],
  'Mancare': ['\ud83c\udf4e','\ud83c\udf4a','\ud83c\udf4b','\ud83c\udf47','\ud83c\udf53','\ud83e\uded0','\ud83c\udf52','\ud83c\udf51','\ud83e\udd6d','\ud83c\udf4d','\ud83e\udd65','\ud83e\udd5d','\ud83c\udf45','\ud83e\udd51','\ud83c\udf46','\ud83e\udd66','\ud83e\udd6c','\ud83e\udd52','\ud83c\udf3d','\ud83e\udd55','\ud83e\uddc4','\ud83e\uddc5','\ud83e\udd54','\ud83c\udf60','\ud83c\udf54','\ud83c\udf5f','\ud83c\udf2d','\ud83c\udf55','\ud83e\udd6a','\ud83c\udf2e','\ud83c\udf2f','\ud83e\udd57','\ud83c\udf5c','\ud83c\udf5d','\ud83c\udf5e','\ud83e\udd50','\ud83e\uddc0','\ud83e\udd5a','\ud83c\udf73','\ud83e\uddc7','\ud83e\udd5e','\ud83e\uddc8','\ud83c\udf71','\ud83c\udf58','\ud83c\udf59','\ud83c\udf5a','\ud83c\udf5b','\ud83e\udd5f','\ud83e\uddc6','\ud83e\udd58','\ud83c\udf72','\ud83e\udd6b','\ud83c\udf7a','\ud83c\udf7b','\ud83e\udd42','\ud83c\udf77','\ud83e\udd43','\ud83c\udf78','\ud83c\udf79','\u2615','\ud83c\udf75','\ud83e\uddc3','\ud83e\udd64','\ud83e\uddcb','\ud83e\uddc1','\ud83c\udf70','\ud83c\udf82','\ud83c\udf69','\ud83c\udf6a','\ud83c\udf6b','\ud83c\udf6c','\ud83c\udf6d','\ud83c\udf6f','\ud83c\udf66','\ud83c\udf68','\ud83c\udf67','\ud83e\uddca'],
  'Activitati': ['\u26bd','\ud83c\udfc0','\ud83c\udfc8','\u26be','\ud83e\udd4e','\ud83c\udfd0','\ud83c\udfc9','\ud83c\udfbe','\ud83e\udd4f','\ud83c\udfb3','\ud83c\udff8','\ud83e\udd4d','\ud83c\udfd3','\ud83c\udfcb\ufe0f','\ud83d\udeb4','\ud83c\udfc7','\ud83c\udfca','\ud83e\udd3d','\ud83e\uddd7','\ud83e\udd3a','\ud83e\udd4b','\ud83e\udd4a','\ud83d\udef9','\ud83e\udd3c','\ud83c\udfbf','\u26f7\ufe0f','\ud83c\udfc2','\ud83c\udfc4','\ud83d\udeb5','\ud83c\udfc6','\ud83e\udd47','\ud83e\udd48','\ud83e\udd49','\ud83c\udf96\ufe0f','\ud83c\udf97\ufe0f','\ud83c\udf9f\ufe0f','\ud83c\udfaa','\ud83c\udfad','\ud83c\udfa8','\ud83c\udfac','\ud83c\udfa4','\ud83c\udfa7','\ud83c\udfbc','\ud83c\udfb9','\ud83c\udfb8','\ud83c\udfba','\ud83c\udfbb','\ud83e\udd41','\ud83e\ude98','\ud83c\udfb2','\u265f\ufe0f','\ud83c\udfae','\ud83c\udfaf','\ud83c\udfb0','\ud83e\udde9','\ud83e\ude84','\ud83e\ude85','\ud83c\udfa0','\ud83c\udfa1','\ud83c\udfa2'],
  'Obiecte': ['\ud83d\udca1','\ud83d\udd26','\ud83d\udd6f\ufe0f','\ud83d\udcb0','\ud83d\udcb5','\ud83d\udc8e','\ud83d\udd11','\ud83d\udddd\ufe0f','\ud83d\udd10','\ud83d\udd12','\ud83d\udd13','\ud83d\udd28','\u26cf\ufe0f','\ud83e\ude9b','\ud83d\udd27','\ud83d\udd29','\ud83e\uddf2','\ud83e\ude9c','\ud83d\udee0\ufe0f','\ud83d\udd17','\ud83e\uddf0','\ud83e\uddef','\ud83d\uded2','\ud83e\ude9e','\ud83d\udecb\ufe0f','\ud83e\ude91','\ud83d\udebf','\ud83d\udec1','\ud83e\uddf9','\ud83e\uddfa','\ud83e\uddfb','\ud83e\uddfc','\ud83e\uddf4','\ud83e\ude92','\ud83e\uddfd','\ud83d\uddd1\ufe0f','\ud83d\udc88','\ud83e\uddf3','\ud83c\udf02','\u2614','\u26a1','\ud83d\udd2e','\ud83d\uddbc\ufe0f','\ud83c\udfa8','\ud83d\udcf1','\ud83d\udcbb','\u2328\ufe0f','\ud83d\udda5\ufe0f','\ud83d\udda8\ufe0f','\ud83d\uddb1\ufe0f','\ud83d\udcbe','\ud83d\udcbf','\ud83d\udcc0','\ud83d\udcf7','\ud83d\udcf8','\ud83d\udcf9','\ud83c\udfa5','\ud83d\udcde','\u260e\ufe0f','\ud83d\udcfa','\ud83d\udcfb','\ud83c\udf99\ufe0f','\u23f1\ufe0f','\u23f0','\ud83d\udd70\ufe0f','\u231a','\ud83d\udce1','\ud83d\udd2d','\ud83d\udd2c'],
  'Simboluri': ['\u2764\ufe0f','\ud83e\udde1','\ud83d\udc9b','\ud83d\udc9a','\ud83d\udc99','\ud83d\udc9c','\ud83d\udda4','\ud83e\udd0d','\ud83e\udd0e','\ud83d\udc94','\u2763\ufe0f','\ud83d\udcaf','\ud83d\udca2','\ud83d\udca5','\ud83d\udcab','\u2728','\ud83c\udf1f','\u2b50','\ud83d\udca6','\ud83d\udca8','\ud83d\udcac','\ud83d\udcad','\ud83d\uddef\ufe0f','\ud83d\udd14','\ud83d\udd15','\ud83d\udeab','\u26d4','\u274c','\u2705','\u2714\ufe0f','\u2795','\u2796','\u2797','\ud83d\udd31','\u269c\ufe0f','\u267b\ufe0f','\u2734\ufe0f','\u2747\ufe0f','\u203c\ufe0f','\ud83d\udd05','\ud83d\udd06','\ud83d\udcf6','\ud83d\udcb2','\ud83d\udd34','\ud83d\udfe0','\ud83d\udfe1','\ud83d\udfe2','\ud83d\udd35','\ud83d\udfe3','\u26ab','\u26aa','\ud83d\udfe4','\ud83d\udd36','\ud83d\udd37','\ud83d\udd38','\ud83d\udd39','\ud83d\udd3a','\ud83d\udd3b','\ud83d\udca0','\ud83d\udd18','\ud83d\udd32','\ud83d\udd33','\u25aa\ufe0f','\u25ab\ufe0f'],
  'Acvatice': ['\ud83c\udf0a','\ud83c\udfd6\ufe0f','\ud83c\udfdd\ufe0f','\u26f5','\ud83d\udea4','\ud83d\udee5\ufe0f','\ud83d\udef3\ufe0f','\ud83d\udea2','\u2693','\ud83c\udfa3','\ud83e\udd3f','\ud83e\udd88','\ud83d\udc2c','\ud83d\udc33','\ud83d\udc0b','\ud83d\udc1f','\ud83d\udc20','\ud83d\udc21','\ud83e\udd91','\ud83d\udc19','\ud83e\udd90','\ud83e\udd80','\ud83e\udd9e','\ud83e\uddaa','\ud83d\udc1a','\ud83e\udeb8','\ud83d\udca7','\ud83c\udfca','\ud83e\udd3d','\ud83d\udea3','\ud83c\udfc4'],
};

/* ========================================================== CanvasEditor */
export default function CanvasEditor() {
  const navigate       = useNavigate();
  const [searchParams] = useSearchParams();
  const projectId      = searchParams.get('id');
  const viewMode       = searchParams.get('mode') === 'view';
  const returnTo       = searchParams.get('returnTo');
  const queryClient    = useQueryClient();

  const canvasRef     = useRef(null);
  const fabricRef     = useRef(null);
  const fabricModule  = useRef(null);
  const historyRef    = useRef({ stack:[], pointer:-1 });
  const autoSaveTimer = useRef(null);
  const pagesRef      = useRef([{ id:'page_1', name:'Pagina 1', json:null }]);
  const savedJsonRef  = useRef(null);
  const fileInputRef    = useRef(null);
  const isLoadingCanvas  = useRef(false);
  const overlayRef    = useRef(null);
  const selBoxRef     = useRef(null);

  const [fabricLoaded,  setFabricLoaded]  = useState(false);
  const [title,         setTitle]         = useState('Proiect');
  const [editingTitle,  setEditingTitle]  = useState(false);
  const [zoom,          setZoom]          = useState(1);
  const [activeTool,    setActiveTool]    = useState('select');
  const [selected,      setSelected]      = useState(null);
  const [fillColor,     setFillColor]     = useState('#0891B2');
  const [strokeColor,   setStrokeColor]   = useState('#374151');
  const [textColor,     setTextColor]     = useState('#000000');
  const [strokeWidth,   setStrokeWidth]   = useState(2);
  const [fontSize,      setFontSize]      = useState(24);
  const [fontFamily,    setFontFamily]    = useState('Arial');
  const [saving,        setSaving]        = useState(false);
  const [canUndo,       setCanUndo]       = useState(false);
  const [canRedo,       setCanRedo]       = useState(false);
  const [pages,         setPages]         = useState([{ id:'page_1', name:'Pagina 1' }]);
  const [currentPageIndex, setCurrentPageIndex] = useState(0);
  const [imageUrl,      setImageUrl]      = useState('');
  const [imageDialog,   setImageDialog]   = useState(false);
  const [imageSearchOpen,  setImageSearchOpen]  = useState(false);
  const [imageSearchQuery, setImageSearchQuery] = useState('');
  const [imageSearchPage,  setImageSearchPage]  = useState(1);
  const [imageSearchMode,  setImageSearchMode]  = useState('editorial');
  const [aiPrompt,      setAiPrompt]      = useState('');
  const [aiGenerating,  setAiGenerating]  = useState(false);
  const [aiResults,     setAiResults]     = useState([]);
  const [layers,        setLayers]        = useState([]);
  const [activeSection, setActiveSection] = useState(null);
  const [isMobile,      setIsMobile]      = useState(false);
  const [mobileSheetOpen, setMobileSheetOpen] = useState(false);
  const [mobileSection, setMobileSection] = useState(null);
  const [colorPickerTarget, setColorPickerTarget] = useState(null);
  const [colorPickerPos,    setColorPickerPos]    = useState({ x:0, y:56 });
  const [showGrid,      setShowGrid]      = useState(false);
  const [exportDialog,  setExportDialog]  = useState(false);
  const [brushSize,     setBrushSize]     = useState(5);
  const [emojiCategory,  setEmojiCategory]  = useState('Frecvente');
  const [selectionBox,  setSelectionBox]  = useState(null);
  const canvasContainerRef = useRef(null);

  /* responsive */
  useEffect(() => {
    const check = () => setIsMobile(window.innerWidth < 768);
    check(); window.addEventListener('resize', check);
    return () => window.removeEventListener('resize', check);
  }, []);

  /* layers sync */
  useEffect(() => {
    const canvas = fabricRef.current; if (!canvas) return;
    const update = () => {
      const objs = canvas.getObjects();
      const typeCounts = {};
      setLayers(objs.map((o, i) => {
        const baseName = o.type==='i-text'||o.type==='text' ? (o.text?.slice(0,20)||'Text') : o.type==='rect'?'Dreptunghi':o.type==='circle'?'Cerc':o.type==='triangle'?'Triunghi':o.type==='image'?'Imagine':o.type;
        typeCounts[o.type] = (typeCounts[o.type] || 0) + 1;
        return {
          id: i, type:o.type,
          name: `${baseName} ${typeCounts[o.type]}`,
          visible:o.visible!==false,
          locked:!!o.lockMovementX,
          selected:canvas.getActiveObjects().includes(o),
          zIndex: i,
        };
      }).reverse());
    };
    ['object:added','object:removed','object:modified','selection:created','selection:updated','selection:cleared'].forEach(ev=>canvas.on(ev,update));
    update();
    return () => ['object:added','object:removed','object:modified','selection:created','selection:updated','selection:cleared'].forEach(ev=>canvas.off(ev,update));
   
  }, [fabricRef.current]);

  /* pinch-zoom */
  useEffect(() => {
    const el = canvasRef.current; if (!el) return;
    let startDist=0, startZoom=1;
    const onTS = e => { if(e.touches.length===2){ startDist=Math.hypot(e.touches[0].pageX-e.touches[1].pageX,e.touches[0].pageY-e.touches[1].pageY); startZoom=zoom; } };
    const onTM = e => { if(e.touches.length===2){ e.preventDefault(); const d=Math.hypot(e.touches[0].pageX-e.touches[1].pageX,e.touches[0].pageY-e.touches[1].pageY); const nz=Math.min(Math.max(startZoom*(d/startDist),0.2),3); setZoom(nz); } };
    el.addEventListener('touchstart',onTS,{passive:true}); el.addEventListener('touchmove',onTM,{passive:false});
    return () => { el.removeEventListener('touchstart',onTS); el.removeEventListener('touchmove',onTM); };
   
  }, [zoom]);

  /* load project */
  const { data:project, isLoading:projectLoading } = useQuery({
    queryKey:['canvas-project',projectId],
    queryFn:()=>canvasApi.get(projectId),
    enabled:!!projectId,
    staleTime: 0,
    gcTime: 0,
  });
  const saveMutation = useMutation({
    mutationFn:({id,body})=>canvasApi.save(id,body),
    onSuccess:()=>queryClient.invalidateQueries({queryKey:['canvas-projects']}),
    onError:()=>toast.error('Eroare la salvare'),
  });

  /* fabric init */
  useEffect(() => {
    let mounted=true;
    import('fabric').then(mod=>{ if(!mounted)return; fabricModule.current=mod.fabric||mod.default||mod; setFabricLoaded(true); }).catch(()=>toast.error('Eroare la incarcarea editorului'));
    return ()=>{ mounted=false; };
  }, []);

  useEffect(() => {
    if(!fabricLoaded||!canvasRef.current||!project) return;
    const fabric=fabricModule.current; if(!fabric) return;
    const canvas=new fabric.Canvas(canvasRef.current,{ width:project.width||800, height:project.height||600, backgroundColor:'#ffffff', selection:!viewMode, isDrawingMode:false, preserveObjectStacking:true });
    fabricRef.current=canvas;
    if(project.canvas_json){
      try{
        const parsed=JSON.parse(project.canvas_json);
        let pagesData = parsed.pages&&Array.isArray(parsed.pages)&&parsed.pages.length>0 ? parsed.pages : [{id:'page_1',name:'Pagina 1',json:project.canvas_json}];
        pagesRef.current=pagesData; savedJsonRef.current=project.canvas_json;
        setPages(pagesData.map(p=>({id:p.id,name:p.name}))); setCurrentPageIndex(0);
        const firstJson=pagesData[0].json;
        if(firstJson){ isLoadingCanvas.current=true; canvas.loadFromJSON(typeof firstJson==='string'?JSON.parse(firstJson):firstJson,()=>{
          isLoadingCanvas.current=false;canvas.renderAll();
          /* restore history from sessionStorage AFTER canvas loads */
          try{ const savedHist=sessionStorage.getItem(`canvas-history-${projectId}`); if(savedHist){ const parsed=JSON.parse(savedHist); historyRef.current.stack=parsed.stack; historyRef.current.pointer=parsed.pointer; setCanUndo(parsed.pointer>0); setCanRedo(parsed.pointer<parsed.stack.length-1); } else { _saveHistory(); } }catch{ _saveHistory(); }
        }); }
        else { canvas.renderAll(); _saveHistory(); }
      } catch { pagesRef.current=[{id:'page_1',name:'Pagina 1',json:null}]; setPages([{id:'page_1',name:'Pagina 1'}]); canvas.renderAll(); }
    } else { pagesRef.current=[{id:'page_1',name:'Pagina 1',json:null}]; setPages([{id:'page_1',name:'Pagina 1'}]); }
    setTitle(project.title||'Proiect');
    /* fit-to-page on load */
    const fitZoom = () => {
      const cw = project.width || 800;
      const ch = project.height || 600;
      const availW = window.innerWidth - (isMobile ? 0 : 64) - 48;
      const availH = window.innerHeight - 56 - 56 - 48;
      const z = Math.min(availW / cw, availH / ch, 1);
      setZoom(Math.max(z, 0.2));
    };
    fitZoom();
    window.addEventListener('resize', fitZoom);
    /* selection style */
    canvas.selectionColor = 'rgba(6, 182, 212, 0.15)';
    canvas.selectionBorderColor = '#06b6d4';
    canvas.selectionLineWidth = 2;
    const updateSel=()=>{ const obj=canvas.getActiveObject(); setSelected(obj||null); if(obj){ if(obj.type==='i-text'||obj.type==='text'){setFontFamily(obj.fontFamily||'Arial');setFontSize(obj.fontSize||24);setTextColor(obj.fill||'#000000');}else{setFillColor(obj.fill||'#0891B2');setStrokeColor(obj.stroke||'#374151');setStrokeWidth(obj.strokeWidth||2);} } };
    canvas.on('selection:created',updateSel); canvas.on('selection:updated',updateSel); canvas.on('selection:cleared',()=>setSelected(null));
    canvas.on('object:modified',()=>{_saveHistory();_scheduleAutoSave();}); canvas.on('object:added',()=>{_saveHistory();_scheduleAutoSave();}); canvas.on('object:removed',()=>{_saveHistory();_scheduleAutoSave();});
    return ()=>{
      /* persist history to sessionStorage */
      try{ sessionStorage.setItem(`canvas-history-${projectId}`,JSON.stringify(historyRef.current)); }catch{}
      window.removeEventListener('resize', fitZoom); canvas.dispose(); fabricRef.current=null; if(autoSaveTimer.current)clearTimeout(autoSaveTimer.current);
    };
   
  }, [fabricLoaded, project?.id]);

  /* history */
  const _saveHistory = useCallback(()=>{ if(!fabricRef.current||isLoadingCanvas.current)return; const json=JSON.stringify(fabricRef.current.toJSON()); const h=historyRef.current; h.stack=h.stack.slice(0,h.pointer+1); h.stack.push(json); h.pointer=h.stack.length-1; setCanUndo(h.pointer>0); setCanRedo(false); },[]);
  const undo = useCallback(()=>{ const h=historyRef.current; if(h.pointer<=0||!fabricRef.current)return; h.pointer-=1; isLoadingCanvas.current=true; fabricRef.current.loadFromJSON(JSON.parse(h.stack[h.pointer]),()=>{isLoadingCanvas.current=false;fabricRef.current.renderAll();setCanUndo(h.pointer>0);setCanRedo(true);}); },[]);
  const redo = useCallback(()=>{ const h=historyRef.current; if(h.pointer>=h.stack.length-1||!fabricRef.current)return; h.pointer+=1; isLoadingCanvas.current=true; fabricRef.current.loadFromJSON(JSON.parse(h.stack[h.pointer]),()=>{isLoadingCanvas.current=false;fabricRef.current.renderAll();setCanUndo(true);setCanRedo(h.pointer<h.stack.length-1);}); },[]);

  /* autosave */
  const _scheduleAutoSave = useCallback(()=>{ if(viewMode)return; if(autoSaveTimer.current)clearTimeout(autoSaveTimer.current); autoSaveTimer.current=setTimeout(()=>_doSave(false),5000); },[viewMode]);
  const _doSave = useCallback(async(showToast=true)=>{ if(!fabricRef.current||!projectId||viewMode)return; setSaving(true); try{ const currentJson=JSON.stringify(fabricRef.current.toJSON()); pagesRef.current[currentPageIndex]={...pagesRef.current[currentPageIndex],json:currentJson}; const canvasJson=JSON.stringify({version:'5.3.0',pages:pagesRef.current}); savedJsonRef.current=canvasJson; const dataUrl=currentPageIndex===0?fabricRef.current.toDataURL({format:'png',multiplier:0.3}):null; await saveMutation.mutateAsync({id:projectId,body:{canvas_json:canvasJson,title}}); if(dataUrl){try{const blob=await(await fetch(dataUrl)).blob();await canvasApi.thumb(projectId,blob);}catch{}} queryClient.invalidateQueries({queryKey:['canvas-projects']}); if(showToast)toast.success('Salvat!',{duration:1200}); }finally{setSaving(false);} },[projectId,viewMode,title,saveMutation,currentPageIndex,queryClient]);

  /* pages */
  const switchPage = useCallback((newIdx)=>{ const canvas=fabricRef.current; if(!canvas||newIdx===currentPageIndex)return; pagesRef.current[currentPageIndex]={...pagesRef.current[currentPageIndex],json:JSON.stringify(canvas.toJSON())}; setCurrentPageIndex(newIdx); const pg=pagesRef.current[newIdx]; if(pg?.json){isLoadingCanvas.current=true;canvas.loadFromJSON(typeof pg.json==='string'?JSON.parse(pg.json):pg.json,()=>{isLoadingCanvas.current=false;canvas.renderAll();historyRef.current={stack:[],pointer:-1};_saveHistory();});}else{canvas.clear();canvas.backgroundColor='#ffffff';canvas.renderAll();historyRef.current={stack:[],pointer:-1};_saveHistory();} },[currentPageIndex,_saveHistory]);
  const addPage = useCallback(()=>{ const newId=`page_${Date.now()}`; const newPage={id:newId,name:`Pagina ${pagesRef.current.length+1}`,json:null}; pagesRef.current=[...pagesRef.current,newPage]; setPages(pagesRef.current.map(p=>({id:p.id,name:p.name}))); switchPage(pagesRef.current.length-1); },[switchPage]);
  const deletePage = useCallback((idx)=>{ if(pagesRef.current.length<=1){toast.error('Nu poti sterge singura pagina');return;} pagesRef.current=pagesRef.current.filter((_,i)=>i!==idx); const next=Math.min(idx,pagesRef.current.length-1); setPages(pagesRef.current.map(p=>({id:p.id,name:p.name}))); const canvas=fabricRef.current; if(canvas){const pg=pagesRef.current[next];if(pg?.json){isLoadingCanvas.current=true;canvas.loadFromJSON(typeof pg.json==='string'?JSON.parse(pg.json):pg.json,()=>{isLoadingCanvas.current=false;canvas.renderAll();});}else{canvas.clear();canvas.backgroundColor='#ffffff';canvas.renderAll();}} setCurrentPageIndex(next); },[]);

  /* revert */
  const revertToSaved = useCallback(async()=>{ if(!savedJsonRef.current||!fabricRef.current)return; try{ const parsed=JSON.parse(savedJsonRef.current); const pagesData=parsed.pages&&Array.isArray(parsed.pages)?parsed.pages:[{id:'page_1',name:'Pagina 1',json:savedJsonRef.current}]; pagesRef.current=pagesData; setPages(pagesData.map(p=>({id:p.id,name:p.name}))); setCurrentPageIndex(0); const firstJson=pagesData[0].json; if(firstJson){isLoadingCanvas.current=true;fabricRef.current.loadFromJSON(typeof firstJson==='string'?JSON.parse(firstJson):firstJson,()=>{isLoadingCanvas.current=false;fabricRef.current.renderAll();historyRef.current={stack:[],pointer:-1};_saveHistory();});}else{fabricRef.current.clear();fabricRef.current.backgroundColor='#ffffff';fabricRef.current.renderAll();} toast.success('Revenit la ultima versiune salvata'); }catch{toast.error('Eroare la revert');} },[_saveHistory]);

  /* keyboard */
  useEffect(()=>{
    const handler=e=>{ if(e.target.tagName==='INPUT'||e.target.tagName==='TEXTAREA')return; const canvas=fabricRef.current; if(!canvas)return; if((e.ctrlKey||e.metaKey)&&e.key==='z'){e.preventDefault();undo();}else if((e.ctrlKey||e.metaKey)&&e.key==='y'){e.preventDefault();redo();}else if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault();_doSave(true);}else if(e.key==='Delete'||e.key==='Backspace'){const active=canvas.getActiveObjects();if(active.length){active.forEach(o=>canvas.remove(o));canvas.discardActiveObject();canvas.renderAll();}}else if((e.ctrlKey||e.metaKey)&&e.key==='c'){const obj=canvas.getActiveObject();if(obj)obj.clone(cloned=>{canvas._clipboard=cloned;});}else if((e.ctrlKey||e.metaKey)&&e.key==='v'){if(canvas._clipboard){canvas._clipboard.clone(cloned=>{canvas.discardActiveObject();cloned.set({left:cloned.left+20,top:cloned.top+20});if(cloned.type==='activeSelection'){cloned.canvas=canvas;cloned.forEachObject(o=>canvas.add(o));cloned.setCoords();}else{canvas.add(cloned);}canvas.setActiveObject(cloned);canvas.requestRenderAll();_saveHistory();});}} };
    window.addEventListener('keydown',handler); return ()=>window.removeEventListener('keydown',handler);
  },[undo,redo,_doSave,_saveHistory]);

  /* tools */
  const setTool = useCallback((tool)=>{ const canvas=fabricRef.current; if(!canvas)return; setActiveTool(tool); canvas.isDrawingMode=tool==='draw'||tool==='eraser'; if(tool==='draw'){canvas.freeDrawingBrush.color=strokeColor;canvas.freeDrawingBrush.width=brushSize;}else if(tool==='eraser'){canvas.freeDrawingBrush.color='#ffffff';canvas.freeDrawingBrush.width=brushSize*3;} },[strokeColor,brushSize]);

  const addShape = useCallback((type)=>{ const canvas=fabricRef.current; const fabric=fabricModule.current; if(!canvas||!fabric)return; const common={left:100+Math.random()*80,top:80+Math.random()*80,fill:fillColor,stroke:strokeColor,strokeWidth}; let obj; if(type==='rect')obj=new fabric.Rect({...common,width:120,height:80,rx:6,ry:6}); else if(type==='circle')obj=new fabric.Circle({...common,radius:50}); else if(type==='triangle')obj=new fabric.Triangle({...common,width:100,height:100}); else if(type==='line')obj=new fabric.Line([0,0,160,0],{left:100,top:150,stroke:strokeColor,strokeWidth:strokeWidth+1,fill:''}); else if(type==='star'){const pts=[];for(let i=0;i<10;i++){const r=i%2===0?50:20;const a=(Math.PI*i)/5-Math.PI/2;pts.push({x:r*Math.cos(a),y:r*Math.sin(a)});}obj=new fabric.Polygon(pts,{...common});} if(obj){canvas.add(obj);canvas.setActiveObject(obj);canvas.renderAll();} setActiveTool('select');canvas.isDrawingMode=false; },[fillColor,strokeColor,strokeWidth]);

  const addText = useCallback((preset='body')=>{ const canvas=fabricRef.current; const fabric=fabricModule.current; if(!canvas||!fabric)return; const presets={heading:{text:'Titlu principal',fontSize:48,fontWeight:'bold'},sub:{text:'Subtitlu',fontSize:28,fontWeight:'normal'},body:{text:'Text normal',fontSize:18,fontWeight:'normal'}}; const p=presets[preset]||presets.body; const t=new fabric.IText(p.text,{left:80+Math.random()*60,top:80+Math.random()*60,fontSize:p.fontSize,fontFamily,fontWeight:p.fontWeight,fill:textColor}); canvas.add(t);canvas.setActiveObject(t);canvas.renderAll();t.enterEditing();setActiveTool('select'); },[fontFamily,textColor]);

  const addImage = useCallback(()=>{ const canvas=fabricRef.current; const fabric=fabricModule.current; if(!canvas||!fabric||!imageUrl.trim())return; fabric.Image.fromURL(imageUrl.trim(),(img)=>{const maxW=canvas.width*0.55;if(img.width>maxW)img.scaleToWidth(maxW);img.set({left:60,top:60});canvas.add(img);canvas.setActiveObject(img);canvas.renderAll();_saveHistory();},{crossOrigin:'anonymous'}); setImageDialog(false);setImageUrl(''); },[imageUrl,_saveHistory]);

  const handleFileUpload = useCallback((file)=>{ if(!file||!fabricRef.current||!fabricModule.current)return; const reader=new FileReader(); reader.onload=e=>{ const fabric=fabricModule.current; fabric.Image.fromURL(e.target.result,(img)=>{const maxW=fabricRef.current.width*0.6;if(img.width>maxW)img.scaleToWidth(maxW);img.set({left:60,top:60});fabricRef.current.add(img);fabricRef.current.setActiveObject(img);fabricRef.current.renderAll();_saveHistory();}); }; reader.readAsDataURL(file); },[_saveHistory]);

  const generateAIImage = useCallback(async()=>{ if(!aiPrompt.trim()||aiGenerating)return; setAiGenerating(true); try{const res=await apiClient.post('/api/canvas/ai/generate',{prompt:aiPrompt}); if(res.data?.url)setAiResults(prev=>[{url:res.data.url,prompt:aiPrompt},...prev.slice(0,7)]);}catch{toast.error('Generarea imaginii nu este disponibila momentan');}finally{setAiGenerating(false);} },[aiPrompt,aiGenerating]);
  const addAIImageToCanvas = useCallback((url)=>{ const fabric=fabricModule.current; const canvas=fabricRef.current; if(!fabric||!canvas)return; fabric.Image.fromURL(url,(img)=>{const maxW=canvas.width*0.6;if(img.width>maxW)img.scaleToWidth(maxW);img.set({left:60,top:60});canvas.add(img);canvas.setActiveObject(img);canvas.renderAll();_saveHistory();},{crossOrigin:'anonymous'}); },[_saveHistory]);

  const deleteSelected  = useCallback(()=>{ const canvas=fabricRef.current; if(!canvas)return; canvas.getActiveObjects().forEach(o=>canvas.remove(o)); canvas.discardActiveObject();canvas.renderAll(); },[]);
  const duplicateSelected = useCallback(()=>{ const canvas=fabricRef.current; if(!canvas)return; const obj=canvas.getActiveObject(); if(!obj)return; obj.clone(cloned=>{cloned.set({left:cloned.left+20,top:cloned.top+20});canvas.add(cloned);canvas.setActiveObject(cloned);canvas.renderAll();_saveHistory();}); },[_saveHistory]);
  const bringForward  = useCallback(()=>{ const canvas=fabricRef.current; const obj=canvas?.getActiveObject(); if(obj){canvas.bringForward(obj);canvas.renderAll();_saveHistory();const objs=canvas.getObjects();setLayers(objs.map((o,i)=>({id:i,type:o.type,name:o.type==='i-text'||o.type==='text'?(o.text?.slice(0,20)||'Text'):o.type==='rect'?'Dreptunghi':o.type==='circle'?'Cerc':o.type==='triangle'?'Triunghi':o.type==='image'?'Imagine':'Forma',visible:o.visible!==false,locked:!!o.lockMovementX,selected:canvas.getActiveObjects().includes(o),})).reverse());} },[_saveHistory]);
  const sendBackward  = useCallback(()=>{ const canvas=fabricRef.current; const obj=canvas?.getActiveObject(); if(obj){canvas.sendBackwards(obj);canvas.renderAll();_saveHistory();const objs=canvas.getObjects();setLayers(objs.map((o,i)=>({id:i,type:o.type,name:o.type==='i-text'||o.type==='text'?(o.text?.slice(0,20)||'Text'):o.type==='rect'?'Dreptunghi':o.type==='circle'?'Cerc':o.type==='triangle'?'Triunghi':o.type==='image'?'Imagine':'Forma',visible:o.visible!==false,locked:!!o.lockMovementX,selected:canvas.getActiveObjects().includes(o),})).reverse());} },[_saveHistory]);

  /* property appliers */
  const applyFill       = useCallback(c=>{setFillColor(c);const obj=fabricRef.current?.getActiveObject();if(obj&&obj.type!=='i-text'&&obj.type!=='text'){obj.set('fill',c);fabricRef.current.renderAll();}},[]);
  const applyStroke     = useCallback(c=>{setStrokeColor(c);const obj=fabricRef.current?.getActiveObject();if(obj){obj.set('stroke',c);fabricRef.current.renderAll();}if(fabricRef.current?.isDrawingMode)fabricRef.current.freeDrawingBrush.color=c;},[]);
  const applyTextColor  = useCallback(c=>{setTextColor(c);const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('fill',c);fabricRef.current.renderAll();}},[]);
  const applyFontSize   = useCallback(s=>{setFontSize(s);const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('fontSize',s);fabricRef.current.renderAll();}},[]);
  const applyFontFamily = useCallback(ff=>{setFontFamily(ff);const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('fontFamily',ff);fabricRef.current.renderAll();}},[]);
  const applyBold       = useCallback(()=>{ const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('fontWeight',obj.fontWeight==='bold'?'normal':'bold');fabricRef.current.renderAll();}},[]);
  const applyItalic     = useCallback(()=>{ const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('fontStyle',obj.fontStyle==='italic'?'normal':'italic');fabricRef.current.renderAll();}},[]);
  const applyUnderline  = useCallback(()=>{ const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('underline',!obj.underline);fabricRef.current.renderAll();}},[]);
  const applyAlign      = useCallback(a=>{ const obj=fabricRef.current?.getActiveObject();if(obj&&(obj.type==='i-text'||obj.type==='text')){obj.set('textAlign',a);fabricRef.current.renderAll();}},[]);

  /* zoom */
  const zoomIn    = ()=>setZoom(z=>Math.min(z+0.1,3));
  const zoomOut   = ()=>setZoom(z=>Math.max(z-0.1,0.2));
  const zoomReset = ()=>setZoom(1);

  /* layer ops */
  const toggleLayerVisibility = idx=>{const canvas=fabricRef.current;if(!canvas)return;const obj=canvas.getObjects()[idx];if(obj){obj.visible=!obj.visible;canvas.renderAll();}};
  const selectLayer            = idx=>{const canvas=fabricRef.current;if(!canvas)return;const obj=canvas.getObjects()[idx];if(obj){canvas.setActiveObject(obj);canvas.renderAll();}};
  const deleteLayer            = idx=>{const canvas=fabricRef.current;if(!canvas)return;const obj=canvas.getObjects()[idx];if(obj){canvas.remove(obj);canvas.renderAll();}};
  const moveLayer              = useCallback((fromId,toId)=>{const canvas=fabricRef.current;if(!canvas||fromId===toId)return;const objs=canvas.getObjects();const fromIdx=fromId;const toIdx=toId;if(fromIdx<0||toIdx<0||fromIdx>=objs.length||toIdx>=objs.length)return;const obj=objs[fromIdx];canvas.moveTo(obj,toIdx);canvas.renderAll();_saveHistory();const typeCounts={};setLayers(canvas.getObjects().map((o,i)=>{const baseName=o.type==='i-text'||o.type==='text'?(o.text?.slice(0,20)||'Text'):o.type==='rect'?'Dreptunghi':o.type==='circle'?'Cerc':o.type==='triangle'?'Triunghi':o.type==='image'?'Imagine':o.type;typeCounts[o.type]=(typeCounts[o.type]||0)+1;return{id:i,type:o.type,name:`${baseName} ${typeCounts[o.type]}`,visible:o.visible!==false,locked:!!o.lockMovementX,selected:canvas.getActiveObjects().includes(o),zIndex:i,};}).reverse());},[_saveHistory]);

  /* grid */
  useEffect(()=>{
    const canvas=fabricRef.current; if(!canvas)return;
    if(showGrid){const gc=document.createElement('canvas');gc.width=40;gc.height=40;const ctx=gc.getContext('2d');ctx.strokeStyle='rgba(99,102,241,0.12)';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(40,0);ctx.lineTo(40,40);ctx.stroke();canvas.setBackgroundColor(new(fabricModule.current?.Pattern||Object)({source:gc,repeat:'repeat'}),canvas.renderAll.bind(canvas));}
    else{canvas.setBackgroundColor('#ffffff',canvas.renderAll.bind(canvas));}
  },[showGrid]);

  /* export */
  const exportAs = useCallback(async (format)=>{ const canvas=fabricRef.current; if(!canvas)return; let url,filename; if(format==='png'){url=canvas.toDataURL({format:'png',multiplier:2});filename=`${title}.png`;}else if(format==='jpg'){url=canvas.toDataURL({format:'jpeg',multiplier:2,quality:0.9});filename=`${title}.jpg`;}else if(format==='svg'){const svg=canvas.toSVG();url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));filename=`${title}.svg`;}else if(format==='json'){const json=JSON.stringify(canvas.toJSON(),null,2);url=URL.createObjectURL(new Blob([json],{type:'application/json'}));filename=`${title}.json`;}else if(format==='pdf'){try{const{jsPDF}=require('jspdf');const dataUrl=canvas.toDataURL({format:'png',multiplier:2});const pdf=new jsPDF({orientation:canvas.width>canvas.height?'l':'p',unit:'px',format:[canvas.width,canvas.height]});pdf.addImage(dataUrl,'PNG',0,0,canvas.width,canvas.height);pdf.save(`${title}.pdf`);setExportDialog(false);toast.success('PDF exportat!');return;}catch{toast.error('PDF nu este disponibil');return;}}else if(format==='pptx'){try{const PptxGenJS=(await import('pptxgenjs')).default;const pptx=new PptxGenJS();const wIn=parseFloat((canvas.width/96).toFixed(2));const hIn=parseFloat((canvas.height/96).toFixed(2));pptx.defineLayout({name:'CANVAS',width:wIn,height:hIn});pptx.layout='CANVAS';const slide=pptx.addSlide();const dataUrl=canvas.toDataURL({format:'png',multiplier:2});slide.addImage({data:dataUrl,x:0,y:0,w:wIn,h:hIn});await pptx.writeFile({fileName:`${title}.pptx`});setExportDialog(false);toast.success('PPTX exportat!');return;}catch(e){toast.error('PPTX nu este disponibil: '+e.message);return;}} if(!url)return; const a=document.createElement('a');a.href=url;a.download=filename;a.click(); if(format!=='png'&&format!=='jpg')URL.revokeObjectURL(url); setExportDialog(false);toast.success(`Exportat ca ${format.toUpperCase()}`); },[fabricRef,title]);

  /* color picker */
  const openColorPicker = (target,e)=>{ const rect=e.currentTarget.getBoundingClientRect(); setColorPickerPos({x:Math.min(rect.left,window.innerWidth-240),y:rect.bottom+8}); setColorPickerTarget(prev=>prev===target?null:target); };
  const isText = selected?.type==='i-text'||selected?.type==='text';
  const currentColor = colorPickerTarget==='fill'?fillColor:colorPickerTarget==='stroke'?strokeColor:textColor;
  const applyCurrentColor = colorPickerTarget==='fill'?applyFill:colorPickerTarget==='stroke'?applyStroke:applyTextColor;

  /* -- loading -- */
  if(projectLoading||!fabricLoaded){ return (
    <div className="fixed inset-0 flex items-center justify-center bg-white">
      <div className="text-center">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-cyan-500 to-teal-600 flex items-center justify-center mx-auto mb-4 shadow-xl shadow-cyan-200"><Palette className="w-8 h-8 text-white"/></div>
        <Loader2 className="w-6 h-6 animate-spin text-cyan-500 mx-auto mb-2"/>
        <p className="text-sm text-gray-500">Se incarca editorul...</p>
      </div>
    </div>
  ); }

  /* ----------------------------------------------------------- RENDER */
  return (
    <div className="fixed inset-0 flex flex-col bg-white select-none overflow-hidden font-sans">

      {/* TOP BAR */}
      <div className="h-14 border-b border-gray-200 bg-white flex items-center px-3 gap-1.5 shrink-0 z-40 shadow-sm">
        <button onClick={async()=>{ await _doSave(false); navigate(returnTo || '/CanvasDashboard'); }} className="w-9 h-9 flex items-center justify-center rounded-lg hover:bg-gray-100 text-gray-600 transition-colors shrink-0"><ArrowLeft className="w-4 h-4"/></button>
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-cyan-500 to-teal-600 flex items-center justify-center shrink-0"><Palette className="w-4 h-4 text-white"/></div>
        {!viewMode && (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button className="hidden sm:flex items-center gap-1 px-2.5 py-1.5 rounded-lg hover:bg-gray-100 text-sm font-medium text-gray-700 transition-colors">Fisier <ChevronDown className="w-3.5 h-3.5 text-gray-400"/></button>
            </DropdownMenuTrigger>
            <DropdownMenuContent className="w-48">
              <DropdownMenuItem onClick={()=>_doSave(true)}><Save className="w-4 h-4 mr-2 text-gray-500"/>Salveaza<span className="ml-auto text-xs text-gray-400">Ctrl+S</span></DropdownMenuItem>
              <DropdownMenuItem onClick={revertToSaved}><RotateCcw className="w-4 h-4 mr-2 text-gray-500"/>Revert</DropdownMenuItem>
              <DropdownMenuSeparator/>
              <DropdownMenuItem onClick={addPage}><FilePlus2 className="w-4 h-4 mr-2 text-gray-500"/>Pagina noua</DropdownMenuItem>
              <DropdownMenuSeparator/>
              <DropdownMenuItem onClick={()=>setExportDialog(true)}><Download className="w-4 h-4 mr-2 text-gray-500"/>Exporta...</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        )}
        <div className="h-5 w-px bg-gray-200 mx-0.5 hidden sm:block"/>
        {!viewMode && (
          <div className="flex items-center gap-0.5">
            <button onClick={undo} disabled={!canUndo} className="w-10 h-10 flex items-center justify-center rounded-lg hover:bg-gray-100 active:bg-gray-200 disabled:opacity-30 text-gray-600 transition-colors touch-manipulation select-none" title="Ctrl+Z"><Undo2 className="w-4 h-4"/></button>
            <button onClick={redo} disabled={!canRedo} className="w-10 h-10 flex items-center justify-center rounded-lg hover:bg-gray-100 active:bg-gray-200 disabled:opacity-30 text-gray-600 transition-colors touch-manipulation select-none" title="Ctrl+Y"><Redo2 className="w-4 h-4"/></button>
            <button onClick={revertToSaved} className="hidden sm:flex w-10 h-10 items-center justify-center rounded-lg hover:bg-gray-100 active:bg-gray-200 text-gray-500 transition-colors touch-manipulation select-none" title="Revert la ultima salvare" aria-label="Revert la ultima salvare"><RotateCcw className="w-3.5 h-3.5"/></button>
          </div>
        )}
        {!viewMode && (
          <div className="hidden md:flex items-center gap-1.5 text-xs text-gray-400 px-1">
            {saving?<><Loader2 className="w-3 h-3 animate-spin"/><span>Salvare...</span></>:<><div className="w-1.5 h-1.5 bg-green-400 rounded-full"/><span>Salvat</span></>}
          </div>
        )}
        <div className="flex-1"/>
        <div className="flex items-center justify-center min-w-0">
          {editingTitle?(
            <Input autoFocus value={title} onChange={e=>setTitle(e.target.value)} onBlur={()=>setEditingTitle(false)} onKeyDown={e=>e.key==='Enter'&&setEditingTitle(false)} className="h-8 text-sm text-center w-40 sm:w-56 border-cyan-300"/>
          ):(
            <button onClick={()=>!viewMode&&setEditingTitle(true)} className="text-sm font-semibold text-gray-800 hover:bg-gray-100 px-3 py-1.5 rounded-lg max-w-[160px] truncate transition-colors" title={title}>{title}</button>
          )}
        </div>
        <div className="flex-1"/>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="flex items-center gap-1.5 h-9 px-3 sm:px-4 rounded-xl bg-cyan-600 hover:bg-cyan-700 text-white text-sm font-semibold transition-colors shrink-0"><Download className="w-4 h-4"/><span className="hidden sm:inline">Exporta</span><ChevronDown className="w-3.5 h-3.5 opacity-70"/></button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-40">
            {[['png','PNG'],['jpg','JPG'],['svg','SVG'],['pdf','PDF'],['pptx','PPTX'],['json','JSON']].map(([fmt,lbl])=>(
              <DropdownMenuItem key={fmt} onClick={()=>exportAs(fmt)}><FileImage className="w-3.5 h-3.5 mr-2 text-gray-400"/>{lbl}</DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
        {!viewMode && (
          <button onClick={()=>_doSave(true)} disabled={saving} className="hidden md:flex items-center gap-1.5 h-9 px-3 rounded-xl border border-gray-200 hover:bg-gray-50 text-gray-700 text-sm font-medium transition-colors disabled:opacity-50 shrink-0"><Save className="w-3.5 h-3.5"/><span>Salveaza</span></button>
        )}
        {isMobile && !viewMode && (
          <button onClick={()=>{setMobileSection('menu');setMobileSheetOpen(true);}} className="w-9 h-9 flex items-center justify-center rounded-lg hover:bg-gray-100 text-gray-600"><MoreHorizontal className="w-5 h-5"/></button>
        )}
      </div>

      {/* CONTEXT TOOLBAR */}
      <AnimatePresence>
        {selected && !viewMode && (
          <motion.div initial={{height:0,opacity:0}} animate={{height:44,opacity:1}} exit={{height:0,opacity:0}} transition={{duration:0.15}}
            className="border-b border-gray-200 bg-white flex items-center px-3 gap-0.5 shrink-0 overflow-hidden z-30">
            {isText ? (<>
              <select value={fontFamily} onChange={e=>applyFontFamily(e.target.value)} className="h-8 text-xs border border-gray-200 rounded-lg px-2 bg-white text-gray-700 max-w-[130px] hidden md:block">{FONT_FAMILIES.map(f=><option key={f} value={f}>{f}</option>)}</select>
              <div className="h-5 w-px bg-gray-200 mx-1 hidden md:block"/>
              <select value={fontSize} onChange={e=>applyFontSize(Number(e.target.value))} className="h-8 w-16 text-xs border border-gray-200 rounded-lg px-1 bg-white text-gray-700">{FONT_SIZES.map(s=><option key={s} value={s}>{s}</option>)}</select>
              <div className="h-5 w-px bg-gray-200 mx-1"/>
              <button onClick={applyBold} className="w-8 h-8 rounded-lg font-bold text-sm hover:bg-gray-100 text-gray-700">B</button>
              <button onClick={applyItalic} className="w-8 h-8 rounded-lg italic text-sm hover:bg-gray-100 text-gray-700">I</button>
              <button onClick={applyUnderline} className="w-8 h-8 rounded-lg underline text-sm hover:bg-gray-100 text-gray-700">U</button>
              <div className="h-5 w-px bg-gray-200 mx-1 hidden sm:block"/>
              <button onClick={()=>applyAlign('left')} className="hidden sm:flex w-8 h-8 rounded-lg hover:bg-gray-100 items-center justify-center text-gray-600"><AlignLeft className="w-3.5 h-3.5"/></button>
              <button onClick={()=>applyAlign('center')} className="hidden sm:flex w-8 h-8 rounded-lg hover:bg-gray-100 items-center justify-center text-gray-600"><AlignCenter className="w-3.5 h-3.5"/></button>
              <button onClick={()=>applyAlign('right')} className="hidden sm:flex w-8 h-8 rounded-lg hover:bg-gray-100 items-center justify-center text-gray-600"><AlignRight className="w-3.5 h-3.5"/></button>
              <div className="h-5 w-px bg-gray-200 mx-1"/>
              <button onClick={e=>openColorPicker('text',e)} className="flex items-center gap-1.5 h-8 px-2 rounded-lg hover:bg-gray-100 transition-colors"><div className="w-4 h-4 rounded border border-gray-300" style={{backgroundColor:textColor}}/><span className="text-xs text-gray-600 hidden sm:inline">Culoare</span></button>
            </>) : (<>
              <button onClick={e=>openColorPicker('fill',e)} className="flex items-center gap-1.5 h-8 px-2 rounded-lg hover:bg-gray-100 transition-colors"><div className="w-5 h-5 rounded-md border border-gray-300 shadow-sm" style={{backgroundColor:fillColor}}/><span className="text-xs text-gray-600 hidden sm:inline">Umplere</span></button>
              <button onClick={e=>openColorPicker('stroke',e)} className="flex items-center gap-1.5 h-8 px-2 rounded-lg hover:bg-gray-100 transition-colors"><div className="w-5 h-5 rounded-md border-2" style={{borderColor:strokeColor,backgroundColor:'transparent'}}/><span className="text-xs text-gray-600 hidden sm:inline">Contur</span></button>
              <div className="h-5 w-px bg-gray-200 mx-1"/>
              <label className="hidden sm:flex items-center gap-1.5 h-8 px-2 text-xs text-gray-600">
                Grosime<input type="range" min={0} max={20} value={strokeWidth} onChange={e=>{const v=Number(e.target.value);setStrokeWidth(v);const obj=fabricRef.current?.getActiveObject();if(obj){obj.set('strokeWidth',v);fabricRef.current.renderAll();}}} className="w-20 accent-cyan-500"/><span className="text-gray-500">{strokeWidth}px</span>
              </label>
            </>)}
            <div className="ml-auto flex items-center gap-0.5">
              <button onClick={duplicateSelected} className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-gray-100 text-gray-500" aria-label="Duplică selecția"><Copy className="w-3.5 h-3.5"/></button>
              <button onClick={bringForward} className="flex w-8 h-8 items-center justify-center rounded-lg hover:bg-gray-100 text-gray-500" aria-label="Adu stratul în față"><ChevronUp className="w-3.5 h-3.5"/></button>
              <button onClick={sendBackward} className="flex w-8 h-8 items-center justify-center rounded-lg hover:bg-gray-100 text-gray-500" aria-label="Trimite stratul în spate"><ChevronDown className="w-3.5 h-3.5"/></button>
              <div className="h-5 w-px bg-gray-200 mx-1"/>
              <button onClick={deleteSelected} className="w-8 h-8 flex items-center justify-center rounded-lg hover:bg-red-50 text-red-400"><Trash2 className="w-3.5 h-3.5"/></button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* MAIN AREA */}
      <div className="flex flex-1 overflow-hidden">

        {/* Left Icon Bar */}
        {!isMobile && !viewMode && (
          <div className="w-16 border-r border-gray-200 bg-white flex flex-col items-center pt-3 pb-2 gap-1 shrink-0">
            {SECTIONS.map(({id,icon:Icon,label})=>(
              <button key={id} onClick={()=>setActiveSection(s=>s===id?null:id)}
                className={cn('w-[54px] h-[52px] rounded-xl flex flex-col items-center justify-center gap-1 transition-all',
                  activeSection===id?'bg-cyan-50 text-cyan-600':'text-gray-500 hover:bg-gray-50 hover:text-gray-700')}>
                <Icon className="w-5 h-5"/><span className="text-[10px] font-medium leading-none">{label}</span>
              </button>
            ))}
          </div>
        )}

        {/* Left Content Panel */}
        <AnimatePresence>
          {activeSection && !isMobile && !viewMode && (
            <motion.div key={activeSection} initial={{width:0,opacity:0}} animate={{width:272,opacity:1}} exit={{width:0,opacity:0}} transition={{type:'spring',stiffness:500,damping:40}}
              className="border-r border-gray-200 bg-white flex flex-col shrink-0 overflow-hidden" style={{width:272}}>
              <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100 shrink-0">
                <h3 className="text-sm font-semibold text-gray-800">{SECTIONS.find(s=>s.id===activeSection)?.label}</h3>
                <button onClick={()=>setActiveSection(null)} className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors"><X className="w-3.5 h-3.5 text-gray-400"/></button>
              </div>
              <div className="flex-1 overflow-y-auto">

                {activeSection==='elements' && (
                  <div className="p-3">
                    <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Forme</p>
                    <div className="grid grid-cols-3 gap-2">
                      {[{type:'rect',icon:Square,label:'Dreptunghi'},{type:'circle',icon:Circle,label:'Cerc'},{type:'triangle',icon:Triangle,label:'Triunghi'},{type:'line',icon:Minus,label:'Linie'},{type:'star',icon:Star,label:'Stea'}].map(({type,icon:Icon,label})=>(
                        <button key={type} onClick={()=>addShape(type)} className="flex flex-col items-center gap-2 p-3 rounded-xl border border-gray-200 hover:border-cyan-300 hover:bg-cyan-50 transition-all group">
                          <Icon className="w-6 h-6 text-gray-600 group-hover:text-cyan-600"/><span className="text-[10px] text-gray-500 group-hover:text-cyan-600">{label}</span>
                        </button>
                      ))}
                    </div>
                    <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mt-4 mb-3">Culoare implicita</p>
                    <div className="flex flex-wrap gap-1.5">
                      {DEFAULT_COLORS.map(c=><button key={c} onClick={()=>setFillColor(c)} className={cn('w-7 h-7 rounded-lg border-2 transition-all hover:scale-110',fillColor===c?'border-cyan-500 scale-110':'border-transparent')} style={{backgroundColor:c}}/>)}
                    </div>
                  </div>
                )}

                {activeSection==='text' && (
                  <div className="p-3 space-y-2">
                    {[{p:'heading',label:'Titlu principal',cls:'text-base font-bold',sub:'48px'},{p:'sub',label:'Subtitlu',cls:'text-sm font-semibold',sub:'28px'},{p:'body',label:'Text normal',cls:'text-xs',sub:'18px'}].map(({p,label,cls,sub})=>(
                      <button key={p} onClick={()=>addText(p)} className="w-full flex items-center gap-3 p-3 rounded-xl border border-gray-200 hover:border-cyan-300 hover:bg-cyan-50 transition-all group">
                        <Type className="w-5 h-5 text-gray-500 group-hover:text-cyan-600 shrink-0"/>
                        <div className="text-left"><div className={`${cls} text-gray-700 group-hover:text-cyan-700`}>{label}</div><div className="text-xs text-gray-400">{sub}</div></div>
                      </button>
                    ))}
                    <div className="pt-2">
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Font</p>
                      <select value={fontFamily} onChange={e=>setFontFamily(e.target.value)} className="w-full h-9 text-sm border border-gray-200 rounded-xl px-3 bg-white text-gray-700 focus:outline-none focus:ring-2 focus-visible:ring-cyan-300">{FONT_FAMILIES.map(f=><option key={f} value={f}>{f}</option>)}</select>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Dimensiune</p>
                      <select value={fontSize} onChange={e=>setFontSize(Number(e.target.value))} className="w-full h-9 text-sm border border-gray-200 rounded-xl px-3 bg-white text-gray-700 focus:outline-none focus:ring-2 focus-visible:ring-cyan-300">{FONT_SIZES.map(s=><option key={s} value={s}>{s}px</option>)}</select>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Culoare</p>
                      <div className="flex flex-wrap gap-1.5">{DEFAULT_COLORS.map(c=><button key={c} onClick={()=>setTextColor(c)} className={cn('w-7 h-7 rounded-lg border-2 transition-all hover:scale-110',textColor===c?'border-cyan-500 scale-110':'border-transparent')} style={{backgroundColor:c}}/>)}</div>
                    </div>
                  </div>
                )}

                {activeSection==='image' && (
                  <div className="p-3 space-y-3">
                    <button onClick={()=>fileInputRef.current?.click()} className="w-full flex items-center gap-3 h-11 px-4 rounded-xl border-2 border-dashed border-cyan-300 hover:border-cyan-400 hover:bg-cyan-50 text-cyan-600 transition-all font-medium text-sm"><Upload className="w-4 h-4"/>Incarca imagine</button>
                    <input ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={e=>{if(e.target.files?.[0])handleFileUpload(e.target.files[0]);e.target.value='';}}/>
                    <button onClick={()=>setImageDialog(true)} className="w-full flex items-center gap-3 h-10 px-4 rounded-xl border border-gray-200 hover:border-gray-300 hover:bg-gray-50 text-gray-600 transition-all text-sm"><ExternalLink className="w-4 h-4"/>Adauga din URL</button>
                    <button onClick={()=>setImageSearchOpen(true)} className="w-full flex items-center gap-3 h-10 px-4 rounded-xl border border-gray-200 hover:border-gray-300 hover:bg-gray-50 text-gray-600 transition-all text-sm"><Camera className="w-4 h-4"/>Fotografii ({{IMAGE_SEARCH_PROVIDER}})</button>
                  </div>
                )}

                {activeSection==='emoji' && (
                  <div className="flex flex-col h-full">
                    {/* Category tabs */}
                    <div className="flex overflow-x-auto gap-1 px-3 py-2 border-b border-gray-100 shrink-0 scrollbar-hide" onWheel={e=>{e.preventDefault();e.currentTarget.scrollLeft+=e.deltaY;}}>
                      {Object.keys(EMOJI_CATEGORIES).map(cat=>(
                        <button key={cat} onClick={()=>setEmojiCategory(cat)}
                          className={cn('flex-shrink-0 px-2.5 py-1 rounded-lg text-xs font-medium transition-all',
                            emojiCategory===cat?'bg-cyan-100 text-cyan-700':'text-gray-500 hover:bg-gray-100')}>
                          {cat}
                        </button>
                      ))}
                    </div>
                    {/* Emoji grid */}
                    <div className="flex-1 overflow-y-auto p-2">
                      <div className="grid grid-cols-7 gap-0.5">
                        {(EMOJI_CATEGORIES[emojiCategory]||[]).map((em,i)=>(
                          <button key={i} onClick={()=>{
                            const canvas=fabricRef.current; const fabric=fabricModule.current; if(!canvas||!fabric)return;
                            const t=new fabric.IText(em,{left:80+Math.random()*60,top:80+Math.random()*60,fontSize:48,fontFamily:'"Segoe UI Emoji","Apple Color Emoji","Noto Color Emoji",Arial,sans-serif'});
                            canvas.add(t);canvas.setActiveObject(t);canvas.renderAll();_saveHistory();
                          }}
                            className="flex items-center justify-center w-8 h-8 rounded-lg hover:bg-cyan-50 active:bg-cyan-100 transition-colors text-xl touch-manipulation select-none"
                            title={em}>{em}</button>
                        ))}
                      </div>
                    </div>
                  </div>
                )}

                {activeSection==='draw' && (
                  <div className="p-3 space-y-4">
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Instrument</p>
                      <div className="grid grid-cols-2 gap-2">
                        <button onClick={()=>setTool('draw')} className={cn('flex flex-col items-center gap-2 p-3 rounded-xl border transition-all',activeTool==='draw'?'border-cyan-400 bg-cyan-50 text-cyan-600':'border-gray-200 text-gray-600 hover:border-gray-300 hover:bg-gray-50')}><Pencil className="w-5 h-5"/><span className="text-xs font-medium">Pensula</span></button>
                        <button onClick={()=>setTool('eraser')} className={cn('flex flex-col items-center gap-2 p-3 rounded-xl border transition-all',activeTool==='eraser'?'border-cyan-400 bg-cyan-50 text-cyan-600':'border-gray-200 text-gray-600 hover:border-gray-300 hover:bg-gray-50')}><Eraser className="w-5 h-5"/><span className="text-xs font-medium">Radiera</span></button>
                        <button onClick={()=>setTool('select')} className={cn('flex flex-col items-center gap-2 p-3 rounded-xl border transition-all col-span-2',activeTool==='select'?'border-cyan-400 bg-cyan-50 text-cyan-600':'border-gray-200 text-gray-600 hover:border-gray-300 hover:bg-gray-50')}><span className="text-sm">Selectare</span></button>
                      </div>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Grosime</p>
                      <div className="flex items-center gap-3">
                        <input type="range" min={1} max={40} value={brushSize} onChange={e=>{const v=Number(e.target.value);setBrushSize(v);if(fabricRef.current?.isDrawingMode)fabricRef.current.freeDrawingBrush.width=v;}} className="flex-1 accent-cyan-500"/>
                        <span className="text-sm text-gray-600 w-10 text-right">{brushSize}px</span>
                      </div>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Culoare</p>
                      <div className="flex flex-wrap gap-1.5">{DEFAULT_COLORS.map(c=><button key={c} onClick={()=>applyStroke(c)} className={cn('w-7 h-7 rounded-lg border-2 transition-all hover:scale-110',strokeColor===c?'border-cyan-500 scale-110':'border-transparent')} style={{backgroundColor:c}}/>)}</div>
                    </div>
                  </div>
                )}

                {activeSection==='layers' && (
                  <div className="p-3">
                    <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Straturi ({layers.length})</p>
                    {layers.length===0?(
                      <div className="text-center py-10 text-gray-400 text-sm"><Layers className="w-8 h-8 mx-auto mb-2 opacity-30"/>Niciun element pe canvas</div>
                    ):(
                      <div className="space-y-1">
                        {layers.map((layer,layerIdx)=>(
                          <motion.div
                            key={layer.id}
                            layout={{ type: 'spring', stiffness: 400, damping: 30 }} /* FLIP la reorder (drag HTML5 nativ — whileDrag nu se declanșează fără sistemul de drag framer) */
                            draggable
                            onDragStart={e=>{e.dataTransfer.setData('text/plain',String(layer.id));e.dataTransfer.effectAllowed='move';}}
                            onDragOver={e=>{e.preventDefault();e.dataTransfer.dropEffect='move';}}
                            onDrop={e=>{e.preventDefault();const fromId=Number(e.dataTransfer.getData('text/plain'));moveLayer(fromId,layer.id);}}
                            onClick={()=>selectLayer(layer.id)}
                            className={cn('flex items-center gap-2 px-2 py-2 rounded-xl cursor-pointer transition-all border select-none',layer.selected?'bg-cyan-50 border-cyan-200':'hover:bg-gray-50 border-transparent hover:border-gray-200')}
                          >
                            <button onClick={e=>{e.stopPropagation();toggleLayerVisibility(layer.id);}} className="text-gray-400 hover:text-gray-700 transition-colors" aria-label={layer.visible?'Ascunde stratul':'Arată stratul'}>{layer.visible?<Eye className="w-3.5 h-3.5"/>:<EyeOff className="w-3.5 h-3.5 opacity-30"/>}</button>
                            <GripVertical className="w-3 h-3 text-gray-300 cursor-grab active:cursor-grabbing" aria-hidden="true"/>
                            <span className={cn('text-xs flex-1 truncate',layer.selected?'text-cyan-700 font-medium':'text-gray-600')}>{layer.name}</span>
                            <button onClick={e=>{e.stopPropagation();deleteLayer(layer.id);}} className="text-gray-300 hover:text-red-400 transition-colors" aria-label="Șterge stratul"><Trash2 className="w-3 h-3"/></button>
                          </motion.div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {activeSection==='settings' && (
                  <div className="p-3 space-y-4">
                    {project && (
                      <div><p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">Canvas</p>
                        <div className="bg-gray-50 rounded-xl p-3 text-xs text-gray-600 space-y-1.5">
                          <div className="flex justify-between"><span>Dimensiune</span><span className="font-medium">{project.width}x{project.height}px</span></div>
                          <div className="flex justify-between"><span>Pagini</span><span className="font-medium">{pages.length}</span></div>
                          <div className="flex justify-between"><span>Pagina curenta</span><span className="font-medium">{currentPageIndex+1}</span></div>
                        </div>
                      </div>
                    )}
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Grila</p>
                      <button onClick={()=>setShowGrid(g=>!g)} className={cn('w-full flex items-center justify-between h-10 px-3 rounded-xl border transition-all',showGrid?'border-cyan-300 bg-cyan-50 text-cyan-700':'border-gray-200 text-gray-600 hover:border-gray-300')}>
                        <div className="flex items-center gap-2"><Grid3X3 className="w-4 h-4"/><span className="text-sm">Afiseaza grila</span></div>
                        <div className={cn('w-4 h-4 rounded border-2 flex items-center justify-center',showGrid?'border-cyan-500 bg-cyan-500':'border-gray-300')}>{showGrid&&<Check className="w-3 h-3 text-white"/>}</div>
                      </button>
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2">Actiuni</p>
                      <div className="space-y-1.5">
                        <button onClick={()=>_doSave(true)} disabled={saving} className="w-full flex items-center gap-2 h-9 px-3 rounded-xl border border-gray-200 hover:bg-gray-50 text-sm text-gray-600 transition-colors"><Save className="w-4 h-4"/>Salveaza manual</button>
                        <button onClick={revertToSaved} className="w-full flex items-center gap-2 h-9 px-3 rounded-xl border border-gray-200 hover:bg-gray-50 text-sm text-gray-600 transition-colors"><RotateCcw className="w-4 h-4"/>Revert la salvare</button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Canvas Area */}
        <div className="flex-1 flex flex-col overflow-hidden relative" style={{backgroundColor:'#e8f4f8',backgroundImage:'radial-gradient(circle at 1px 1px,rgba(0,0,0,0.07) 1px,transparent 0)',backgroundSize:'20px 20px'}}>
          <div className="flex-1 overflow-auto flex items-center justify-center p-6 lg:p-10 touch-none" onClick={(e)=>{ if(e.target===e.currentTarget){ const c=fabricRef.current; if(c){ c.discardActiveObject(); c.renderAll(); setSelected(null); } }}} ref={overlayRef}>
            <div className="rounded-lg overflow-hidden relative" style={{transform:`scale(${zoom})`,transformOrigin:'center center',flexShrink:0,boxShadow:'0 4px 6px -1px rgba(0,0,0,0.08),0 10px 40px -4px rgba(0,0,0,0.12)'}}>
              <canvas ref={canvasRef} className="touch-none block"/>
              <div ref={selBoxRef} className="absolute pointer-events-none" style={{border:'2px dashed #f97316',display:'none',zIndex:9999}} />
            </div>
          </div>
          {/* Zoom controls */}
          <div className="absolute bottom-4 right-4 flex items-center gap-1 bg-white rounded-xl shadow-md border border-gray-200 px-2 py-1.5">
            <button onClick={zoomOut} className="w-7 h-7 flex items-center justify-center hover:bg-gray-100 rounded-lg transition-colors text-gray-600" aria-label="Micșorează"><ZoomOut className="w-3.5 h-3.5"/></button>
            <button onClick={zoomReset} className="min-w-[52px] px-1.5 py-0.5 text-xs font-semibold text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">{Math.round(zoom*100)}%</button>
            <button onClick={zoomIn} className="w-7 h-7 flex items-center justify-center hover:bg-gray-100 rounded-lg transition-colors text-gray-600" aria-label="Mărește"><ZoomIn className="w-3.5 h-3.5"/></button>
          </div>
        </div>
      </div>

      {/* PAGE STRIP */}
      {!viewMode && (
        <div className="h-14 border-t border-gray-200 bg-white flex items-center shrink-0">
          {/* Scrollable page tabs */}
          <div className="flex-1 min-w-0 flex items-center gap-1.5 px-3 overflow-x-auto">
            <button onClick={addPage} className="flex-shrink-0 h-9 w-9 rounded-lg bg-gray-100 hover:bg-cyan-50 hover:text-cyan-600 text-gray-500 transition-all flex items-center justify-center text-lg font-light" title="Adauga pagina">+</button>
            {pages.map((page,idx)=>(
              <div key={page.id} className="relative flex-shrink-0 group">
                <button onClick={()=>switchPage(idx)} className={cn('h-9 min-w-[80px] max-w-[120px] px-3 rounded-lg text-xs font-medium transition-all',idx===currentPageIndex?'bg-cyan-600 text-white shadow-sm shadow-cyan-200':'bg-gray-100 text-gray-600 hover:bg-gray-200')}>
                  <span className="truncate block">{page.name}</span>
                </button>
                {pages.length>1&&<button onClick={e=>{e.stopPropagation();deletePage(idx);}} className="absolute -top-1 -right-1 w-4 h-4 bg-red-400 hover:bg-red-500 text-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center text-[10px] z-10">x</button>}
              </div>
            ))}
          </div>
          {/* Fixed right section */}
          <div className="flex-shrink-0 flex items-center px-3 border-l border-gray-100">
            <span className="text-xs text-gray-400">Pag {currentPageIndex+1}/{pages.length}</span>
          </div>
        </div>
      )}

      {/* MOBILE BOTTOM NAV */}
      {isMobile && !viewMode && (
        <div className="h-16 border-t border-gray-200 bg-white flex items-center justify-around shrink-0 z-30">
          {[{id:'elements',icon:Square,label:'Elemente'},{id:'text',icon:Type,label:'Text'},{id:'image',icon:ImageIcon,label:'Imagini'},{id:'draw',icon:Pencil,label:'Desen'}].map(({id,icon:Icon,label})=>(
            <button key={id} onClick={()=>{setMobileSection(id);setMobileSheetOpen(true);}} className="flex flex-col items-center gap-1 w-16 py-2 text-gray-500 hover:text-cyan-600 transition-colors">
              <Icon className="w-5 h-5"/><span className="text-[10px]">{label}</span>
            </button>
          ))}
          <button onClick={()=>{setMobileSection('more');setMobileSheetOpen(true);}} className="flex flex-col items-center gap-1 w-16 py-2 text-gray-500"><MoreHorizontal className="w-5 h-5"/><span className="text-[10px]">Mai mult</span></button>
        </div>
      )}

      {/* MOBILE SHEET */}
      <AnimatePresence>
        {mobileSheetOpen && isMobile && (
          <>
            <motion.div initial={{opacity:0}} animate={{opacity:1}} exit={{opacity:0}} className="fixed inset-0 bg-black/40 z-40" onClick={()=>setMobileSheetOpen(false)}/>
            <motion.div initial={{y:'100%'}} animate={{y:0}} exit={{y:'100%'}} transition={{type:'spring',stiffness:400,damping:40}}
              className="fixed bottom-0 left-0 right-0 bg-white rounded-t-2xl z-50 max-h-[80vh] flex flex-col">
              <div className="w-12 h-1 bg-gray-200 rounded-full mx-auto mt-3 mb-4 shrink-0"/>
              {mobileSection==='more'||mobileSection==='menu'?(
                <div className="px-4 pb-6 overflow-y-auto">
                  <p className="text-sm font-semibold text-gray-800 mb-3">Mai multe</p>
                  <div className="grid grid-cols-4 gap-3">
                    {[{icon:Smile,label:'Emoji',action:()=>setMobileSection('emoji')},{icon:Layers,label:'Straturi',action:()=>setMobileSection('layers')},{icon:Settings,label:'Setari',action:()=>setMobileSection('settings')},{icon:FilePlus2,label:'Pag. noua',action:()=>{addPage();setMobileSheetOpen(false);}}].map(({icon:Icon,label,action},i)=>(
                      <button key={i} onClick={action} className="flex flex-col items-center gap-1.5 p-3 rounded-xl bg-gray-50 hover:bg-cyan-50 transition-all"><Icon className="w-5 h-5 text-gray-600"/><span className="text-[10px] text-gray-500">{label}</span></button>
                    ))}
                  </div>
                  <div className="mt-4 flex gap-2">
                    <button onClick={()=>{undo();setMobileSheetOpen(false);}} disabled={!canUndo} className="flex-1 flex items-center justify-center gap-1.5 h-12 rounded-xl bg-gray-100 active:bg-gray-200 disabled:opacity-40 text-gray-700 text-sm font-medium touch-manipulation select-none"><Undo2 className="w-4 h-4"/>Undo</button>
                    <button onClick={()=>{redo();setMobileSheetOpen(false);}} disabled={!canRedo} className="flex-1 flex items-center justify-center gap-1.5 h-12 rounded-xl bg-gray-100 active:bg-gray-200 disabled:opacity-40 text-gray-700 text-sm font-medium touch-manipulation select-none"><Redo2 className="w-4 h-4"/>Redo</button>
                    <button onClick={()=>{_doSave(true);setMobileSheetOpen(false);}} disabled={saving} className="flex-1 flex items-center justify-center gap-1.5 h-12 rounded-xl bg-cyan-600 active:bg-cyan-800 text-white text-sm font-medium disabled:opacity-60 touch-manipulation select-none"><Save className="w-4 h-4"/>Salveaza</button>
                  </div>
                </div>
              ):(
                <div className="px-4 pb-6 overflow-y-auto flex-1">
                  {mobileSection==='elements'&&<div className="space-y-3"><p className="text-sm font-semibold text-gray-800">Elemente</p><div className="grid grid-cols-4 gap-2">{[{type:'rect',icon:Square,label:'Patrat'},{type:'circle',icon:Circle,label:'Cerc'},{type:'triangle',icon:Triangle,label:'Triunghi'},{type:'line',icon:Minus,label:'Linie'},{type:'star',icon:Star,label:'Stea'}].map(({type,icon:Icon,label})=><button key={type} onClick={()=>{addShape(type);setMobileSheetOpen(false);}} className="flex flex-col items-center gap-1 p-3 rounded-xl bg-gray-50 hover:bg-cyan-50 transition-all"><Icon className="w-5 h-5 text-gray-600"/><span className="text-[10px] text-gray-500">{label}</span></button>)}</div></div>}
                  {mobileSection==='text'&&<div className="space-y-2"><p className="text-sm font-semibold text-gray-800 mb-3">Adauga text</p>{[['heading','Titlu principal','text-xl font-bold'],['sub','Subtitlu','text-base font-semibold'],['body','Text normal','text-sm']].map(([preset,label,cls])=><button key={preset} onClick={()=>{addText(preset);setMobileSheetOpen(false);}} className={`w-full text-left px-4 py-3 rounded-xl border border-gray-200 hover:border-cyan-300 hover:bg-cyan-50 transition-all ${cls}`}>{label}</button>)}</div>}
                  {mobileSection==='image'&&<div className="space-y-3"><p className="text-sm font-semibold text-gray-800">Imagini</p><button onClick={()=>fileInputRef.current?.click()} className="w-full flex items-center gap-3 h-12 px-4 rounded-xl border-2 border-dashed border-cyan-300 hover:bg-cyan-50 text-cyan-600 font-medium"><Upload className="w-5 h-5"/>Incarca imagine</button><button onClick={()=>{setImageSearchOpen(true);setMobileSheetOpen(false);}} className="w-full flex items-center gap-3 h-11 px-4 rounded-xl border border-gray-200 text-gray-600"><Camera className="w-5 h-5"/>Fotografii ({{IMAGE_SEARCH_PROVIDER}})</button><button onClick={()=>{setImageDialog(true);setMobileSheetOpen(false);}} className="w-full flex items-center gap-3 h-11 px-4 rounded-xl border border-gray-200 text-gray-600"><ExternalLink className="w-5 h-5"/>Adauga din URL</button></div>}
                  {mobileSection==='emoji'&&<div><p className="text-sm font-semibold text-gray-800 mb-3">Emoji</p><div className="flex overflow-x-auto gap-1 pb-2 mb-2" onWheel={e=>{e.preventDefault();e.currentTarget.scrollLeft+=e.deltaY;}}>{Object.keys(EMOJI_CATEGORIES).map(cat=><button key={cat} onClick={()=>setEmojiCategory(cat)} className={cn('flex-shrink-0 px-2.5 py-1 rounded-lg text-xs font-medium transition-all',emojiCategory===cat?'bg-cyan-100 text-cyan-700':'text-gray-500 hover:bg-gray-100')}>{cat}</button>)}</div><div className="grid grid-cols-8 gap-1">{(EMOJI_CATEGORIES[emojiCategory]||[]).map((em,i)=><button key={i} onClick={()=>{const canvas=fabricRef.current;const fabric=fabricModule.current;if(!canvas||!fabric)return;const t=new fabric.IText(em,{left:80+Math.random()*60,top:80+Math.random()*60,fontSize:48,fontFamily:'"Segoe UI Emoji","Apple Color Emoji","Noto Color Emoji",Arial,sans-serif'});canvas.add(t);canvas.setActiveObject(t);canvas.renderAll();_saveHistory();setMobileSheetOpen(false);}} className="flex items-center justify-center w-9 h-9 rounded-lg hover:bg-cyan-50 text-xl touch-manipulation select-none">{em}</button>)}</div></div>}
                  {mobileSection==='draw'&&<div className="space-y-4"><p className="text-sm font-semibold text-gray-800">Desen</p><div className="grid grid-cols-2 gap-2">{[['draw',Pencil,'Pensula'],['eraser',Eraser,'Radiera'],['select',Square,'Selectare']].map(([tool,Icon,label])=><button key={tool} onClick={()=>{setTool(tool);setMobileSheetOpen(false);}} className={cn('flex items-center gap-2 h-11 px-4 rounded-xl border transition-all',activeTool===tool?'border-cyan-400 bg-cyan-50 text-cyan-600':'border-gray-200 text-gray-600')}><Icon className="w-4 h-4"/>{label}</button>)}</div><div><p className="text-xs text-gray-500 mb-1">Grosime: {brushSize}px</p><input type="range" min={1} max={40} value={brushSize} onChange={e=>setBrushSize(Number(e.target.value))} className="w-full accent-cyan-500"/></div></div>}
                  {mobileSection==='ai'&&<div className="space-y-3"><p className="text-sm font-semibold text-gray-800">Generare AI</p><textarea value={aiPrompt} onChange={e=>setAiPrompt(e.target.value)} placeholder="Descrie imaginea..." className="w-full h-24 text-sm border border-gray-200 rounded-xl p-3 resize-none focus:outline-none focus:ring-2 focus-visible:ring-cyan-300"/><button onClick={generateAIImage} disabled={!aiPrompt.trim()||aiGenerating} className="w-full h-11 rounded-xl bg-cyan-600 disabled:opacity-50 text-white font-semibold flex items-center justify-center gap-2">{aiGenerating?<><Loader2 className="w-4 h-4 animate-spin"/>Se genereaza...</>:<><Wand2 className="w-4 h-4"/>Genereaza</>}</button>
                  {/* FIX 2026-11-02: aiResults era populat (:271) dar nesarandat niciodata; addAIImageToCanvas era apelat nicaieri — rezultatul generatiei AI era invizibil. */}
                  {aiResults.length>0&&(<div className="space-y-2 pt-1"><p className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Rezultate recente</p>{aiResults.map((r,ri)=><motion.div key={ri+r.url} initial={{opacity:0,scale:0.92}} animate={{opacity:1,scale:1}} transition={{duration:0.2,ease:'easeOut'}} className="rounded-xl border border-gray-200 overflow-hidden bg-white"><img src={r.url} alt={r.prompt||'Imagine generata'} loading="lazy" className="w-full h-28 object-cover"/><button onClick={()=>addAIImageToCanvas(r.url)} className="w-full h-9 flex items-center justify-center gap-1.5 text-xs font-semibold text-cyan-700 hover:bg-cyan-50 transition-colors"><Plus className="w-3.5 h-3.5"/>Adauga pe canvas</button></motion.div>)}</div>)}</div>}
                  {mobileSection==='layers'&&<div><p className="text-sm font-semibold text-gray-800 mb-3">Straturi ({layers.length})</p><div className="space-y-1">{layers.map(layer=><div key={layer.id} onClick={()=>{selectLayer(layer.id);setMobileSheetOpen(false);}} className="flex items-center gap-2 px-3 py-2.5 rounded-xl hover:bg-gray-50 cursor-pointer border border-transparent hover:border-gray-200"><button onClick={e=>{e.stopPropagation();toggleLayerVisibility(layer.id);}}>{layer.visible?<Eye className="w-4 h-4 text-gray-400"/>:<EyeOff className="w-4 h-4 text-gray-300"/>}</button><span className="text-sm text-gray-700 flex-1">{layer.name}</span><button onClick={e=>{e.stopPropagation();deleteLayer(layer.id);}}><Trash2 className="w-3.5 h-3.5 text-gray-300 hover:text-red-400"/></button></div>)}</div></div>}
                  {mobileSection==='settings'&&<div className="space-y-3"><p className="text-sm font-semibold text-gray-800">Setari</p><button onClick={()=>setShowGrid(g=>!g)} className={cn('w-full flex items-center gap-2 h-11 px-4 rounded-xl border transition-all',showGrid?'border-cyan-400 bg-cyan-50 text-cyan-700':'border-gray-200 text-gray-600')}><Grid3X3 className="w-4 h-4"/>{showGrid?'Ascunde grila':'Afiseaza grila'}</button><button onClick={()=>{revertToSaved();setMobileSheetOpen(false);}} className="w-full flex items-center gap-2 h-11 px-4 rounded-xl border border-gray-200 text-gray-600"><RotateCcw className="w-4 h-4"/>Revert la ultima salvare</button></div>}
                </div>
              )}
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* COLOR PICKER POPUP */}
      <AnimatePresence>
        {colorPickerTarget && (
          <>
            <div className="fixed inset-0 z-[100]" onClick={()=>setColorPickerTarget(null)}/>
            <motion.div initial={{opacity:0,scale:0.95,y:-8}} animate={{opacity:1,scale:1,y:0}} exit={{opacity:0,scale:0.95,y:-8}} transition={{duration:0.12}}
              className="fixed z-[101] bg-white rounded-2xl shadow-2xl border border-gray-200 p-4" style={{top:colorPickerPos.y,left:colorPickerPos.x,width:224}}>
              <HexColorPicker color={currentColor} onChange={applyCurrentColor} style={{width:'100%'}}/>
              <div className="grid grid-cols-5 gap-1.5 mt-3">{DEFAULT_COLORS.map(c=><button key={c} onClick={()=>applyCurrentColor(c)} className="w-full aspect-square rounded-lg border-2 border-transparent hover:border-cyan-400 hover:scale-110 transition-all" style={{backgroundColor:c}}/>)}</div>
              <div className="mt-2 flex items-center gap-2"><div className="w-6 h-6 rounded-md border border-gray-200" style={{backgroundColor:currentColor}}/><Input value={currentColor} onChange={e=>applyCurrentColor(e.target.value)} className="h-7 text-xs font-mono flex-1"/></div>
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {/* EXPORT DIALOG */}
      <Dialog open={exportDialog} onOpenChange={setExportDialog}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Exporta design</DialogTitle></DialogHeader>
          <div className="grid grid-cols-2 gap-3 py-2">
            {[{format:'png',label:'PNG',icon:FileImage,desc:'Calitate maxima'},{format:'jpg',label:'JPG',icon:FileImage,desc:'Dimensiune mica'},{format:'svg',label:'SVG',icon:FileType2,desc:'Vector scalabil'},{format:'pdf',label:'PDF',icon:FileText,desc:'Document printabil'},{format:'pptx',label:'PPTX',icon:FileType2,desc:'Prezentare PowerPoint'},{format:'json',label:'JSON',icon:FileCode2,desc:'Re-importabil'}].map(({format,label,icon:Icon,desc})=>(
              <button key={format} onClick={()=>exportAs(format)} className="flex flex-col items-center gap-2 p-4 border-2 border-gray-200 rounded-xl hover:border-cyan-400 hover:bg-cyan-50 transition-all group">
                <Icon className="w-7 h-7 text-gray-400 group-hover:text-cyan-500"/><span className="font-semibold text-gray-700 group-hover:text-cyan-700">{label}</span><span className="text-[10px] text-gray-400 text-center">{desc}</span>
              </button>
            ))}
          </div>
        </DialogContent>
      </Dialog>

      {/* IMAGE URL DIALOG */}
      <Dialog open={imageDialog} onOpenChange={setImageDialog}>
        <DialogContent className="max-w-sm">
          <DialogHeader><DialogTitle>Adauga imagine din URL</DialogTitle></DialogHeader>
          <Input placeholder="https://example.com/image.png" value={imageUrl} onChange={e=>setImageUrl(e.target.value)} onKeyDown={e=>e.key==='Enter'&&addImage()} autoFocus/>
          <DialogFooter>
            <button onClick={()=>setImageDialog(false)} className="px-4 py-2 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50">Anuleaza</button>
            <button onClick={addImage} disabled={!imageUrl.trim()} className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 text-sm text-white font-medium">Adauga</button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* imageSearch PANEL */}
      <AnimatePresence>
        {imageSearchOpen && (
          <ImageSearchPanel query={imageSearchQuery} setQuery={setImageSearchQuery} page={imageSearchPage} setPage={setImageSearchPage} mode={imageSearchMode} setMode={setImageSearchMode} onClose={()=>setImageSearchOpen(false)}
            onInsert={(url,dlLocation)=>{ const canvas=fabricRef.current; const fabric=fabricModule.current; if(!canvas||!fabric)return; apiClient.post('/api/{{IMAGE_SEARCH}}/download-trigger',{download_location:dlLocation}).catch(()=>{}); fabric.Image.fromURL(url,(img)=>{const maxW=canvas.width*0.6;if(img.width>maxW)img.scaleToWidth(maxW);img.set({left:60,top:60});canvas.add(img);canvas.setActiveObject(img);canvas.renderAll();_saveHistory();},{crossOrigin:'anonymous'}); }}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

/* --- ImageSearchPanel --- */
function ImageSearchPanel({ query, setQuery, page, setPage, mode, setMode, onClose, onInsert }) {
  const [inputVal, setInputVal] = useState(query);
  const { data:editorial, isLoading:editLoading } = useQuery({ queryKey:['imageSearch-editorial',page], queryFn:()=>apiClient.get('/api/{{IMAGE_SEARCH}}/editorial',{params:{page,per_page:20}}).then(r=>r.data), staleTime:5*60_000, enabled:mode==='editorial' });
  const { data:searchData, isLoading:searchLoading } = useQuery({ queryKey:['imageSearch-search',query,page], queryFn:()=>apiClient.get('/api/{{IMAGE_SEARCH}}/search',{params:{query,page,per_page:20}}).then(r=>r.data), staleTime:5*60_000, enabled:mode==='search'&&!!query });
  const photos = mode==='editorial'?(editorial||[]):(searchData?.results||[]);
  const totalPages = mode==='search'?(searchData?.total_pages||1):99;
  const isLoading = mode==='editorial'?editLoading:searchLoading;
  const handleSearch = e=>{ e.preventDefault(); if(!inputVal.trim())return; setQuery(inputVal.trim());setMode('search');setPage(1); };
  return (
    <motion.div initial={{x:'100%',opacity:0}} animate={{x:0,opacity:1}} exit={{x:'100%',opacity:0}} transition={{type:'spring',stiffness:320,damping:32}}
      className="fixed right-0 top-0 h-screen w-80 bg-white border-l border-gray-200 shadow-xl z-50 flex flex-col">
      <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
        <div className="flex items-center gap-2"><Camera className="w-4 h-4 text-cyan-500"/><span className="font-semibold text-sm text-gray-800">ImageSearch Photos</span></div>
        <button onClick={onClose} className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors"><X className="w-4 h-4 text-gray-400"/></button>
      </div>
      <form onSubmit={handleSearch} className="px-3 pt-3 pb-2 flex gap-2">
        <div className="relative flex-1"><Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-400"/><input value={inputVal} onChange={e=>setInputVal(e.target.value)} placeholder="Cauta fotografii..." className="w-full pl-8 pr-3 py-2 text-sm border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus-visible:ring-cyan-300"/></div>
        <button type="submit" className="px-3 py-2 bg-cyan-600 text-white text-xs rounded-xl hover:bg-cyan-700 font-medium transition-colors">Cauta</button>
      </form>
      <div className="flex gap-1 px-3 pb-2">
        {[['editorial','Editorial',true],['search',query?`"${query}"`:'Cautare',false]].map(([m,lbl,always])=>(
          <button key={m} disabled={!always&&!query} onClick={()=>{setMode(m);setPage(1);}} className={cn('flex-1 py-1.5 text-xs rounded-lg font-medium transition-colors disabled:opacity-40',mode===m?'bg-cyan-100 text-cyan-700':'text-gray-500 hover:bg-gray-100')}>{lbl}</button>
        ))}
      </div>
      <div className="flex-1 overflow-y-auto px-3 pb-3">
        {isLoading?(<div className="flex items-center justify-center py-16"><Loader2 className="w-6 h-6 animate-spin text-cyan-500"/></div>)
        :photos.length===0?(<div className="text-center py-12 text-gray-400 text-sm">{mode==='search'?'Niciun rezultat':'Se incarca...'}</div>)
        :(<div className="columns-2 gap-2 space-y-2">{photos.map(photo=>(
          <button key={photo.id} onClick={()=>onInsert(photo.regular,photo.download_location)}
            className="group relative w-full break-inside-avoid overflow-hidden rounded-xl border-2 border-transparent hover:border-cyan-400 transition-all">
            <img src={photo.thumb} alt={photo.description||''} className="w-full object-cover" loading="lazy"/>
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/30 transition-colors flex items-end p-1.5 opacity-0 group-hover:opacity-100">
              <span className="text-[10px] text-white/90 truncate">{photo.user}</span>
              <a href={`${photo.user_link}?utm_source=portal_itsm&utm_medium=referral`} target="_blank" rel="noreferrer" onClick={e=>e.stopPropagation()} className="ml-auto text-white/70 hover:text-white"><ExternalLink className="w-3 h-3"/></a>
            </div>
          </button>
        ))}</div>)}
      </div>
      <div className="flex items-center justify-between px-3 py-2 border-t border-gray-100 text-xs text-gray-500">
        <button onClick={()=>setPage(p=>Math.max(1,p-1))} disabled={page<=1} className="flex items-center gap-1 px-2 py-1 rounded-lg hover:bg-gray-100 disabled:opacity-40 transition-colors"><ChevronLeft className="w-3 h-3"/>Anterior</button>
        <span>Pag. {page}</span>
        <button onClick={()=>setPage(p=>Math.min(totalPages,p+1))} disabled={page>=totalPages} className="flex items-center gap-1 px-2 py-1 rounded-lg hover:bg-gray-100 disabled:opacity-40 transition-colors">Urmator<ChevronRight className="w-3 h-3"/></button>
      </div>
      <div className="px-3 py-2 border-t border-gray-100 text-center">
        <a href="https://imageSearch.com/?utm_source=portal_itsm&utm_medium=referral" target="_blank" rel="noreferrer" className="text-[10px] text-gray-400 hover:text-gray-600">Fotografii oferite de ImageSearch</a>
      </div>
    </motion.div>
  );
}
