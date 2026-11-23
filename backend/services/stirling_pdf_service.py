"""
Stirling PDF Integration Service
Proxies requests to the Stirling-PDF container API.
"""
import httpx
import os
import logging

logger = logging.getLogger(__name__)

STIRLING_BASE_URL = os.getenv("STIRLING_PDF_URL", "http://stirling-pdf:8080")

# All available tools organized by category
STIRLING_TOOLS = {
    "general": {
        "label": "General",
        "icon": "FileText",
        "tools": {
            "merge-pdfs": {
                "label": "Unire PDF-uri",
                "description": "Combina mai multe fisiere PDF intr-unul singur",
                "endpoint": "/api/v1/general/merge-pdfs",
                "input_type": "multi_file",
                "accept": ".pdf",
                "params": [
                    {"id": "sortType", "label": "Sortare", "type": "select", "default": "orderProvided",
                     "options": [
                         {"value": "orderProvided", "label": "Ordinea furnizata"},
                         {"value": "byFileName", "label": "Dupa nume fisier"},
                         {"value": "byDateModified", "label": "Dupa data modificarii"},
                         {"value": "byDateCreated", "label": "Dupa data crearii"},
                         {"value": "byPDFTitle", "label": "Dupa titlu PDF"},
                     ]}
                ],
            },
            "split-pages": {
                "label": "Impartire PDF",
                "description": "Imparte un PDF in mai multe fisiere dupa pagini",
                "endpoint": "/api/v1/general/split-pages",
                "input_type": "single_file",
                "accept": ".pdf",
                "output_type": "zip",
                "params": [
                    {"id": "pageNumbers", "label": "Pagini (ex: 1,3,5-8)", "type": "text", "required": True,
                     "placeholder": "1,3,5-8"},
                ],
            },
            "rotate-pdf": {
                "label": "Rotire PDF",
                "description": "Roteste paginile unui PDF",
                "endpoint": "/api/v1/general/rotate-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "angle", "label": "Unghi rotire", "type": "select", "default": "90",
                     "options": [
                         {"value": "90", "label": "90° (dreapta)"},
                         {"value": "180", "label": "180°"},
                         {"value": "270", "label": "270° (stanga)"},
                     ]},
                ],
            },
            "remove-pages": {
                "label": "Stergere pagini",
                "description": "Sterge paginile selectate dintr-un PDF",
                "endpoint": "/api/v1/general/remove-pages",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "pageNumbers", "label": "Pagini de sters (ex: 1,3,5)", "type": "text", "required": True,
                     "placeholder": "1,3,5"},
                ],
            },
            "rearrange-pages": {
                "label": "Rearanjare pagini",
                "description": "Schimba ordinea paginilor intr-un PDF",
                "endpoint": "/api/v1/general/rearrange-pages",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "pageNumbers", "label": "Ordinea noua (ex: 3,1,2,4)", "type": "text", "required": True,
                     "placeholder": "3,1,2,4"},
                ],
            },
            "scale-pages": {
                "label": "Scalare pagini",
                "description": "Modifica dimensiunea paginilor PDF",
                "endpoint": "/api/v1/general/scale-pages",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "pageSize", "label": "Dimensiune pagina", "type": "select", "default": "A4",
                     "options": [
                         {"value": "A4", "label": "A4"},
                         {"value": "A3", "label": "A3"},
                         {"value": "Letter", "label": "Letter"},
                         {"value": "Legal", "label": "Legal"},
                     ]},
                    {"id": "scaleFactor", "label": "Factor scalare", "type": "number", "default": "1",
                     "placeholder": "1.0"},
                ],
            },
            "crop": {
                "label": "Decupare PDF",
                "description": "Decupeaza marginile paginilor PDF",
                "endpoint": "/api/v1/general/crop",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "x", "label": "X (stanga)", "type": "number", "default": "0"},
                    {"id": "y", "label": "Y (sus)", "type": "number", "default": "0"},
                    {"id": "width", "label": "Latime", "type": "number", "default": "595"},
                    {"id": "height", "label": "Inaltime", "type": "number", "default": "842"},
                ],
            },
            "overlay-pdfs": {
                "label": "Suprapunere PDF-uri",
                "description": "Suprapune un PDF peste altul (overlay)",
                "endpoint": "/api/v1/general/overlay-pdfs",
                "input_type": "two_files",
                "accept": ".pdf",
                "params": [
                    {"id": "overlayMode", "label": "Mod suprapunere", "type": "select", "default": "SequentialOverlay",
                     "options": [
                         {"value": "SequentialOverlay", "label": "Secvential"},
                         {"value": "InterleavedOverlay", "label": "Intercalat"},
                         {"value": "FixedRepeatOverlay", "label": "Repetare fixa"},
                     ]},
                ],
            },
        },
    },
    "convert": {
        "label": "Conversie",
        "icon": "ArrowRightLeft",
        "tools": {
            "pdf-to-img": {
                "label": "PDF → Imagini",
                "description": "Converteste paginile PDF in imagini",
                "endpoint": "/api/v1/convert/pdf/img",
                "input_type": "single_file",
                "accept": ".pdf",
                "output_type": "zip",
                "params": [
                    {"id": "imageFormat", "label": "Format imagine", "type": "select", "default": "png",
                     "options": [
                         {"value": "png", "label": "PNG"},
                         {"value": "jpeg", "label": "JPEG"},
                         {"value": "gif", "label": "GIF"},
                         {"value": "webp", "label": "WebP"},
                     ]},
                    {"id": "dpi", "label": "DPI (calitate)", "type": "select", "default": "300",
                     "options": [
                         {"value": "72", "label": "72 DPI (mic)"},
                         {"value": "150", "label": "150 DPI (mediu)"},
                         {"value": "300", "label": "300 DPI (mare)"},
                     ]},
                ],
            },
            "img-to-pdf": {
                "label": "Imagini → PDF",
                "description": "Converteste imagini in fisier PDF",
                "endpoint": "/api/v1/convert/img/pdf",
                "input_type": "multi_file",
                "accept": ".png,.jpg,.jpeg,.gif,.webp,.bmp,.tiff",
                "params": [
                    {"id": "fitOption", "label": "Mod aranjare", "type": "select", "default": "fillPage",
                     "options": [
                         {"value": "fillPage", "label": "Umple pagina"},
                         {"value": "fitDocumentToImage", "label": "Dimensiune imagine"},
                         {"value": "maintainAspectRatio", "label": "Pastreaza proportiile"},
                     ]},
                    {"id": "autoRotate", "label": "Rotire automata", "type": "checkbox", "default": True},
                ],
            },
            "pdf-to-word": {
                "label": "PDF → Word",
                "description": "Converteste PDF in document Word (.docx)",
                "endpoint": "/api/v1/convert/pdf/word",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "outputFormat", "label": "Format", "type": "select", "default": "docx",
                     "options": [
                         {"value": "docx", "label": "DOCX"},
                         {"value": "doc", "label": "DOC"},
                         {"value": "odt", "label": "ODT"},
                     ]},
                ],
            },
            "pdf-to-presentation": {
                "label": "PDF → Prezentare",
                "description": "Converteste PDF in prezentare PowerPoint",
                "endpoint": "/api/v1/convert/pdf/presentation",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "outputFormat", "label": "Format", "type": "select", "default": "pptx",
                     "options": [
                         {"value": "pptx", "label": "PPTX"},
                         {"value": "odp", "label": "ODP"},
                     ]},
                ],
            },
            "pdf-to-html": {
                "label": "PDF → HTML",
                "description": "Converteste PDF in pagina HTML",
                "endpoint": "/api/v1/convert/pdf/html",
                "input_type": "single_file",
                "accept": ".pdf",
                "output_type": "zip",
                "params": [],
            },
            "pdf-to-text": {
                "label": "PDF → Text",
                "description": "Extrage textul din PDF",
                "endpoint": "/api/v1/convert/pdf/text",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "outputFormat", "label": "Format", "type": "select", "default": "txt",
                     "options": [
                         {"value": "txt", "label": "TXT"},
                         {"value": "rtf", "label": "RTF"},
                     ]},
                ],
            },
            "html-to-pdf": {
                "label": "HTML → PDF",
                "description": "Converteste fisier HTML in PDF",
                "endpoint": "/api/v1/convert/html/pdf",
                "input_type": "single_file",
                "accept": ".html,.htm",
                "params": [],
            },
            "file-to-pdf": {
                "label": "Fisier → PDF",
                "description": "Converteste diverse formate in PDF (Word, Excel, etc.)",
                "endpoint": "/api/v1/convert/file/pdf",
                "input_type": "single_file",
                "accept": ".doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.ods,.odp,.txt,.rtf",
                "params": [],
            },
        },
    },
    "security": {
        "label": "Securitate",
        "icon": "Shield",
        "tools": {
            "add-password": {
                "label": "Adauga parola",
                "description": "Protejeaza un PDF cu parola",
                "endpoint": "/api/v1/security/add-password",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "password", "label": "Parola", "type": "password", "required": True},
                    {"id": "ownerPassword", "label": "Parola proprietar (optional)", "type": "password"},
                    {"id": "keyLength", "label": "Nivel criptare", "type": "select", "default": "256",
                     "options": [
                         {"value": "256", "label": "AES 256-bit (recomandat)"},
                         {"value": "128", "label": "AES 128-bit"},
                         {"value": "40", "label": "RC4 40-bit (compatibilitate)"},
                     ]},
                ],
            },
            "remove-password": {
                "label": "Sterge parola",
                "description": "Elimina protectia cu parola de pe un PDF",
                "endpoint": "/api/v1/security/remove-password",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "password", "label": "Parola curenta", "type": "password", "required": True},
                ],
            },
            "add-watermark": {
                "label": "Adauga watermark",
                "description": "Adauga un watermark text pe paginile PDF",
                "endpoint": "/api/v1/security/add-watermark",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "watermarkText", "label": "Text watermark", "type": "text", "required": True,
                     "placeholder": "CONFIDENTIAL"},
                    {"id": "fontSize", "label": "Dimensiune font", "type": "number", "default": "50"},
                    {"id": "rotation", "label": "Rotatie (grade)", "type": "number", "default": "45"},
                    {"id": "opacity", "label": "Opacitate (0-1)", "type": "number", "default": "0.3"},
                    {"id": "widthSpacer", "label": "Spatiere orizontala", "type": "number", "default": "50"},
                    {"id": "heightSpacer", "label": "Spatiere verticala", "type": "number", "default": "50"},
                ],
            },
            "cert-sign": {
                "label": "Semneaza cu certificat",
                "description": "Semneaza digital un PDF cu un certificat PKCS#12",
                "endpoint": "/api/v1/security/cert-sign",
                "input_type": "single_file_with_cert",
                "accept": ".pdf",
                "params": [
                    {"id": "certPassword", "label": "Parola certificat", "type": "password"},
                    {"id": "reason", "label": "Motiv semnare", "type": "text", "placeholder": "Document aprobat"},
                    {"id": "location", "label": "Locatie", "type": "text", "placeholder": "Timisoara, Romania"},
                    {"id": "name", "label": "Nume semnatar", "type": "text", "placeholder": "Nume complet"},
                    {"id": "pageNumber", "label": "Pagina semnatura", "type": "number", "default": "1"},
                ],
            },
            "sanitize-pdf": {
                "label": "Sanitizare PDF",
                "description": "Elimina metadata, scripturi si elemente potential periculoase",
                "endpoint": "/api/v1/security/sanitize-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "removeJavaScript", "label": "Sterge JavaScript", "type": "checkbox", "default": True},
                    {"id": "removeEmbeddedFiles", "label": "Sterge fisiere incorporate", "type": "checkbox", "default": True},
                    {"id": "removeMetadata", "label": "Sterge metadata", "type": "checkbox", "default": True},
                    {"id": "removeLinks", "label": "Sterge link-uri", "type": "checkbox", "default": False},
                    {"id": "removeFonts", "label": "Sterge fonturi", "type": "checkbox", "default": False},
                ],
            },
        },
    },
    "misc": {
        "label": "Utilitare",
        "icon": "Wrench",
        "tools": {
            "compress-pdf": {
                "label": "Compresie PDF",
                "description": "Reduce dimensiunea fisierului PDF",
                "endpoint": "/api/v1/misc/compress-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "optimizeLevel", "label": "Nivel compresie", "type": "select", "default": "3",
                     "options": [
                         {"value": "1", "label": "Minim (calitate maxima)"},
                         {"value": "2", "label": "Recomandat"},
                         {"value": "3", "label": "Bun (echilibrat)"},
                         {"value": "4", "label": "Agresiv (dimensiune mica)"},
                         {"value": "5", "label": "Maxim (calitate redusa)"},
                     ]},
                ],
            },
            "ocr-pdf": {
                "label": "OCR (Recunoastere text)",
                "description": "Adauga strat de text pe PDF-uri scanate folosind OCR",
                "endpoint": "/api/v1/misc/ocr-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "languages", "label": "Limba documentului", "type": "select", "default": "ron",
                     "options": [
                         {"value": "ron", "label": "Romana"},
                         {"value": "eng", "label": "Engleza"},
                         {"value": "deu", "label": "Germana"},
                         {"value": "fra", "label": "Franceza"},
                         {"value": "ron+eng", "label": "Romana + Engleza"},
                     ]},
                    {"id": "ocrType", "label": "Tip OCR", "type": "select", "default": "force-ocr",
                     "options": [
                         {"value": "force-ocr", "label": "Forteaza OCR pe tot (recomandat)"},
                         {"value": "skip-text", "label": "Sari peste text existent"},
                         {"value": "Normal", "label": "Normal"},
                     ]},
                    {"id": "ocrRenderType", "label": "Format OCR", "type": "select", "default": "sandwich",
                     "options": [
                         {"value": "sandwich", "label": "Sandwich (text selectabil, recomandat)"},
                         {"value": "hocr", "label": "hOCR"},
                     ]},
                ],
            },
            "extract-images": {
                "label": "Extrage imagini",
                "description": "Extrage toate imaginile dintr-un PDF",
                "endpoint": "/api/v1/misc/extract-images",
                "input_type": "single_file",
                "accept": ".pdf",
                "output_type": "zip",
                "params": [
                    {"id": "format", "label": "Format imagine", "type": "select", "default": "png",
                     "options": [
                         {"value": "png", "label": "PNG"},
                         {"value": "jpeg", "label": "JPEG"},
                         {"value": "gif", "label": "GIF"},
                     ]},
                ],
            },
            "add-page-numbers": {
                "label": "Adauga numere de pagina",
                "description": "Adauga numere de pagina pe un PDF",
                "endpoint": "/api/v1/misc/add-page-numbers",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "pageNumberPosition", "label": "Pozitie", "type": "select", "default": "BOTTOM_CENTER",
                     "options": [
                         {"value": "BOTTOM_CENTER", "label": "Jos centru"},
                         {"value": "BOTTOM_LEFT", "label": "Jos stanga"},
                         {"value": "BOTTOM_RIGHT", "label": "Jos dreapta"},
                         {"value": "TOP_CENTER", "label": "Sus centru"},
                         {"value": "TOP_LEFT", "label": "Sus stanga"},
                         {"value": "TOP_RIGHT", "label": "Sus dreapta"},
                     ]},
                    {"id": "startingNumber", "label": "Numar start", "type": "number", "default": "1"},
                    {"id": "pagesToNumber", "label": "Pagini (gol = toate)", "type": "text",
                     "placeholder": "1,3,5-8"},
                    {"id": "customText", "label": "Text personalizat (optional)", "type": "text",
                     "placeholder": "Pagina {n}"},
                ],
            },
            "add-stamp": {
                "label": "Adauga stampila",
                "description": "Adauga o stampila text sau imagine pe PDF",
                "endpoint": "/api/v1/misc/add-stamp",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "stampType", "label": "Tip stampila", "type": "select", "default": "text",
                     "options": [
                         {"value": "text", "label": "Text"},
                         {"value": "image", "label": "Imagine"},
                     ]},
                    {"id": "stampText", "label": "Text stampila", "type": "text",
                     "placeholder": "APROBAT"},
                    {"id": "alphabet", "label": "Alfabet", "type": "select", "default": "roman",
                     "options": [
                         {"value": "roman", "label": "Roman (Latin)"},
                         {"value": "arabic", "label": "Arabic"},
                         {"value": "cyrillic", "label": "Chirilic"},
                     ]},
                    {"id": "fontSize", "label": "Dimensiune font", "type": "number", "default": "30"},
                    {"id": "rotation", "label": "Rotatie", "type": "number", "default": "0"},
                    {"id": "opacity", "label": "Opacitate (0-100)", "type": "number", "default": "80"},
                    {"id": "position", "label": "Pozitie", "type": "select", "default": "1",
                     "options": [
                         {"value": "1", "label": "Centru"},
                         {"value": "2", "label": "Sus stanga"},
                         {"value": "3", "label": "Sus dreapta"},
                         {"value": "4", "label": "Jos stanga"},
                         {"value": "5", "label": "Jos dreapta"},
                     ]},
                    {"id": "overrideX", "label": "X personalizat (optional)", "type": "number"},
                    {"id": "overrideY", "label": "Y personalizat (optional)", "type": "number"},
                ],
            },
            "repair-pdf": {
                "label": "Repara PDF",
                "description": "Incearca sa repare un fisier PDF corupt",
                "endpoint": "/api/v1/misc/repair-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [],
            },
            "flatten": {
                "label": "Aplatizare PDF",
                "description": "Aplatizeaza formularele si adnotarile din PDF",
                "endpoint": "/api/v1/misc/flatten",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [
                    {"id": "flattenOnlyForms", "label": "Doar formulare", "type": "checkbox", "default": False},
                ],
            },
            "auto-rename": {
                "label": "Redenumire automata",
                "description": "Redenumeste automat fisierul PDF bazat pe continut",
                "endpoint": "/api/v1/misc/auto-rename",
                "input_type": "single_file",
                "accept": ".pdf",
                "params": [],
            },
            "get-info": {
                "label": "Informatii PDF",
                "description": "Afiseaza informatii detaliate despre fisierul PDF",
                "endpoint": "/api/v1/misc/get-info-on-pdf",
                "input_type": "single_file",
                "accept": ".pdf",
                "output_type": "json",
                "params": [],
            },
        },
    },
}


class StirlingPDFService:
    """Service that proxies requests to the Stirling-PDF container."""

    def get_tools(self):
        """Return all available tools organized by category."""
        return STIRLING_TOOLS

    async def check_health(self) -> dict:
        """Check if Stirling-PDF is healthy."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{STIRLING_BASE_URL}/api/v1/info/status")
                return {"status": "healthy" if resp.status_code == 200 else "unhealthy",
                        "code": resp.status_code}
        except Exception as e:
            return {"status": "unavailable", "error": str(e)}

    async def execute_tool(self, category: str, tool_id: str, files: list, params: dict) -> tuple:
        """
        Execute a Stirling-PDF tool.
        Returns (content_bytes, content_type, filename).
        """
        # Validate tool exists
        cat = STIRLING_TOOLS.get(category)
        if not cat:
            raise ValueError(f"Categoria '{category}' nu exista")
        tool = cat["tools"].get(tool_id)
        if not tool:
            raise ValueError(f"Tool-ul '{tool_id}' nu exista in categoria '{category}'")

        # Use local pdf2docx for PDF→Word to avoid LibreOffice text-box issues
        if category == "convert" and tool_id == "pdf-to-word":
            return await self._convert_pdf_to_word_local(files, params)

        endpoint = tool["endpoint"]
        url = f"{STIRLING_BASE_URL}{endpoint}"

        # Build multipart form data
        form_files = []
        form_data = {}

        for key, value in params.items():
            if value is not None and value != "":
                # Convert booleans to strings for form data
                if isinstance(value, bool):
                    form_data[key] = str(value).lower()
                elif key == "languages" and "+" in str(value):
                    # Stirling PDF expects List<String> — send as repeated form fields
                    form_data[key] = str(value).split("+")
                else:
                    form_data[key] = str(value)

        # Attach files
        for i, (filename, file_bytes, content_type) in enumerate(files):
            if tool.get("input_type") == "multi_file" or tool_id == "merge-pdfs":
                form_files.append(("fileInput", (filename, file_bytes, content_type)))
            elif tool.get("input_type") == "single_file_with_cert" and i == 1:
                form_files.append(("certFile", (filename, file_bytes, content_type)))
            elif tool.get("input_type") == "two_files" and i == 1:
                form_files.append(("overlayFile", (filename, file_bytes, content_type)))
            else:
                form_files.append(("fileInput", (filename, file_bytes, content_type)))

        logger.info(f"Stirling-PDF request: {endpoint} with {len(files)} file(s), params: {list(form_data.keys())}")

        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                resp = await client.post(
                    url,
                    files=form_files,
                    data=form_data,
                )

                if resp.status_code != 200:
                    error_detail = resp.text[:500] if resp.text else f"HTTP {resp.status_code}"
                    logger.error(f"Stirling-PDF error ({resp.status_code}) for {endpoint}: {error_detail}")
                    raise RuntimeError(f"Stirling-PDF error ({resp.status_code}): {error_detail}")

                # Determine output filename
                content_disposition = resp.headers.get("content-disposition", "")
                if "filename=" in content_disposition:
                    out_filename = content_disposition.split("filename=")[-1].strip('"').strip("'")
                else:
                    out_ext = ".pdf"
                    if tool.get("output_type") == "zip":
                        out_ext = ".zip"
                    elif tool.get("output_type") == "json":
                        out_ext = ".json"
                    out_filename = f"{tool_id}-result{out_ext}"

                return resp.content, resp.headers.get("content-type", "application/pdf"), out_filename

        except httpx.TimeoutException:
            raise RuntimeError("Stirling-PDF timeout - fisierul este prea mare sau serverul nu raspunde")
        except httpx.ConnectError:
            raise RuntimeError("Nu se poate conecta la Stirling-PDF. Verificati ca serviciul este pornit.")

    async def _convert_pdf_to_word_local(self, files: list, params: dict) -> tuple:
        """
        Convert PDF to DOCX using pdf2docx, which reconstructs proper paragraph flow,
        headers/footers, and bullet lists — unlike LibreOffice which dumps everything
        into text boxes.
        """
        import asyncio
        import tempfile
        import os

        if not files:
            raise ValueError("Niciun fisier PDF furnizat")

        filename, pdf_bytes, _ = files[0]
        base_name = os.path.splitext(filename)[0] if filename else "document"

        def _do_convert():
            try:
                from pdf2docx import Converter
            except ImportError:
                raise RuntimeError(
                    "Biblioteca pdf2docx nu este instalata. "
                    "Rulati: pip install pdf2docx"
                )

            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as pdf_tmp:
                pdf_tmp.write(pdf_bytes)
                pdf_path = pdf_tmp.name

            docx_path = pdf_path.replace(".pdf", ".docx")
            try:
                cv = Converter(pdf_path)
                cv.convert(docx_path, start=0, end=None)
                cv.close()
                with open(docx_path, "rb") as f:
                    return f.read()
            finally:
                try:
                    os.unlink(pdf_path)
                except OSError:
                    pass
                try:
                    os.unlink(docx_path)
                except OSError:
                    pass

        try:
            docx_bytes = await asyncio.get_event_loop().run_in_executor(None, _do_convert)
        except RuntimeError:
            raise
        except Exception as e:
            logger.error(f"pdf2docx conversion error: {e}")
            raise RuntimeError(f"Eroare la conversia PDF→Word: {e}")

        out_filename = f"{base_name}.docx"
        return (
            docx_bytes,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            out_filename,
        )
