import os
import zipfile
import pytesseract
from pdf2image import convert_from_path
from rich.console import Console
from rich.progress import track
from pdfminer.high_level import extract_text
from PIL import Image
from PyPDF2 import PdfWriter, PdfReader

class ZipFileUTF8(zipfile.ZipFile):
    def _extract_member(self, member, targetpath, pwd):
        # Decodifica corretamente nomes com acentos
        if isinstance(member, zipfile.ZipInfo):
            name = member.filename.encode('cp437').decode('utf-8', errors='replace')
            member.filename = name
        return super()._extract_member(member, targetpath, pwd)

console = Console()

# ==========================
# CONFIGURAÇÕES DE CAMINHO
# ==========================
TES_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA_PATH = r"C:\Program Files\Tesseract-OCR\tessdata"
POPPLER_PATH = r"C:\poppler\poppler-24.08.0\Library\bin"

# Verificação do Tesseract
if os.path.exists(TES_PATH):
    pytesseract.pytesseract.tesseract_cmd = TES_PATH
    os.environ["TESSDATA_PREFIX"] = TESSDATA_PATH
else:
    console.print(f"[red bold]❌ Tesseract não encontrado em {TES_PATH}[/red bold]")
    console.print("Baixe em: https://github.com/UB-Mannheim/tesseract/releases/latest")
    raise SystemExit

# ==========================
# FUNÇÕES
# ==========================

def pdf_legivel(pdf_path, min_chars=20):
    """Verifica se o PDF contém texto real (não apenas imagens)."""
    try:
        texto = extract_text(pdf_path)
        return len(texto.strip()) > min_chars
    except Exception:
        return False


def aplicar_ocr(pdf_path, pdf_saida, lang="por"):
    """Aplica OCR a um PDF e gera uma versão pesquisável."""
    work_dir = os.path.join(os.path.dirname(pdf_saida), "work_temp")
    os.makedirs(work_dir, exist_ok=True)

    try:
        if not os.path.exists(POPPLER_PATH):
            console.print(f"⚠️ [yellow]Poppler não encontrado em {POPPLER_PATH}[/yellow]")
            return False

        console.print(f"📄 [cyan]Convertendo páginas de:[/cyan] {os.path.basename(pdf_path)}")
        imagens = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)

        writer = PdfWriter()
        console.print("🧠 Aplicando OCR nas páginas...")

        for i, img in enumerate(track(imagens, description="OCR em andamento")):
            temp_img_path = os.path.join(work_dir, f"page_{i+1}.png")
            img.save(temp_img_path)

            pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                Image.open(temp_img_path),
                lang=lang,
                extension='pdf'
            )

            ocr_page_path = os.path.join(work_dir, f"page_{i+1}_ocr.pdf")
            with open(ocr_page_path, "wb") as f:
                f.write(pdf_bytes)

            with open(ocr_page_path, "rb") as f:
                reader = PdfReader(f)
                for page in reader.pages:
                    writer.add_page(page)

        with open(pdf_saida, "wb") as out_pdf:
            writer.write(out_pdf)

        console.print(f"✅ [green]OCR concluído com sucesso →[/green] {pdf_saida}")
        return True

    except Exception as e:
        console.print(f"❌ [red]Erro ao aplicar OCR:[/red] {e}")
        return False

    finally:
        # Limpa a pasta temporária
        for file in os.listdir(work_dir):
            try:
                os.remove(os.path.join(work_dir, file))
            except:
                pass


def processar_zip(zip_path, pasta_saida, lang="por"):
    """
    Descompacta o ZIP, percorre PDFs e aplica OCR quando necessário.
    (atualmente extrai tudo em work_temp — em seguida manteremos estrutura e recompactaremos)
    """
    os.makedirs(pasta_saida, exist_ok=True)
    work_dir = os.path.join(os.path.dirname(pasta_saida), "work_temp")
    os.makedirs(work_dir, exist_ok=True)

    total_pdfs = legiveis = ocr_aplicados = 0

    console.print(f"📦 [bold cyan]Descompactando:[/bold cyan] {zip_path}")
    try:

        with ZipFileUTF8(zip_path, "r") as zip_ref:
            zip_ref.extractall(work_dir)

    except Exception as e:
        console.print(f"❌ [red]Erro ao descompactar ZIP:[/red] {e}")
        return

    # Percorre PDFs
    for root, _, files in os.walk(work_dir):
        for file in files:
            if not file.lower().endswith(".pdf"):
                continue

            total_pdfs += 1
            pdf_path = os.path.join(root, file)
            rel_path = os.path.relpath(root, work_dir)
            destino_dir = os.path.join(pasta_saida, rel_path)
            os.makedirs(destino_dir, exist_ok=True)
            destino_path = os.path.join(destino_dir, file)

            console.print(f"\n📄 [white]Analisando:[/white] {file}")

            try:
                if not pdf_legivel(pdf_path):
                    console.print("⚠️ [yellow]Sem texto detectado → aplicando OCR...[/yellow]")
                    if aplicar_ocr(pdf_path, destino_path, lang):
                        ocr_aplicados += 1
                else:
                    console.print("✅ [green]PDF já contém texto → copiando...[/green]")
                    with open(pdf_path, "rb") as fsrc, open(destino_path, "wb") as fdst:
                        fdst.write(fsrc.read())
                    legiveis += 1
            except Exception as e:
                console.print(f"[red]❌ Erro ao processar {file}: {e}[/red]")

    console.rule("[bold blue]Resumo Final[/bold blue]")
    console.print(f"Total de PDFs analisados: [bold]{total_pdfs}[/bold]")
    console.print(f"PDFs legíveis copiados: [green]{legiveis}[/green]")
    console.print(f"PDFs com OCR aplicado: [yellow]{ocr_aplicados}[/yellow]")
    console.print(f"Saída: [bold cyan]{pasta_saida}[/bold cyan]")


if __name__ == "__main__":
    zip_path = "entrada.zip"
    pasta_saida = "pdfs_legiveis"
    processar_zip(zip_path, pasta_saida)