import os
import zipfile
import tempfile
import pytesseract
from pdf2image import convert_from_path
from rich.console import Console
from rich.progress import track
from pdfminer.high_level import extract_text
from PIL import Image
from PyPDF2 import PdfWriter, PdfReader

from rich.console import Console
console = Console()


# Caminho completo do executável
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# Caminho da pasta tessdata (onde estão os arquivos .traineddata)
os.environ["TESSDATA_PREFIX"] = r"C:\Program Files\Tesseract-OCR"

# Caminho fixo do Tesseract (ajuste se estiver em outro local)
TES_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TES_PATH):
    pytesseract.pytesseract.tesseract_cmd = TES_PATH
else:
    from rich.console import Console
    console = Console()
    console.print(f"[red bold]❌ Tesseract não encontrado em {TES_PATH}[/red bold]")
    console.print("Baixe em: https://github.com/UB-Mannheim/tesseract/releases/latest")
    raise SystemExit


console = Console()

# Caminho fixo do Poppler
POPPLER_PATH = r"C:\poppler\bin"

def processar_zip(zip_path, pasta_saida, lang="por"):
    """
    Descompacta o ZIP, percorre PDFs e aplica OCR quando necessário.
    Todos os arquivos são processados dentro de uma subpasta local ./work_temp.
    """
    os.makedirs(pasta_saida, exist_ok=True)

    work_dir = os.path.join(os.path.dirname(pasta_saida), "work_temp")
    os.makedirs(work_dir, exist_ok=True)

    total_pdfs = 0
    legiveis = 0
    ocr_aplicados = 0

    console.print(f"📦 [bold cyan]Descompactando:[/bold cyan] {zip_path}")
    try:
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(work_dir)
    except Exception as e:
        console.print(f"❌ [red]Erro ao descompactar ZIP:[/red] {e}")
        return

    # Percorre os PDFs
    for root, _, files in os.walk(work_dir):
        for file in files:
            if not file.lower().endswith(".pdf"):
                continue

            total_pdfs += 1
            pdf_path = os.path.join(root, file)
            console.print(f"\n📄 [white]Analisando:[/white] {file}")

            try:
                if not pdf_legivel(pdf_path):
                    console.print("⚠️ [yellow]Sem texto detectado → aplicando OCR...[/yellow]")
                    pdf_ocr_path = os.path.join(pasta_saida, file)
                    sucesso = aplicar_ocr(pdf_path, pdf_ocr_path, lang)
                    if sucesso:
                        ocr_aplicados += 1
                else:
                    console.print("✅ [green]PDF já contém texto → copiando...[/green]")
                    destino = os.path.join(pasta_saida, file)
                    with open(pdf_path, "rb") as fsrc, open(destino, "wb") as fdst:
                        fdst.write(fsrc.read())
                    legiveis += 1

            except Exception as e:
                console.print(f"[red]❌ Erro ao processar {file}: {e}[/red]")

    # Limpa a pasta temporária (opcional)
    try:
        for root, _, files in os.walk(work_dir):
            for file in files:
                os.remove(os.path.join(root, file))
    except Exception as e:
        console.print(f"⚠️ [yellow]Falha ao limpar work_temp:[/yellow] {e}")

    console.rule("[bold blue]Resumo Final[/bold blue]")
    console.print(f"Total de PDFs analisados: [bold]{total_pdfs}[/bold]")
    console.print(f"PDFs legíveis copiados: [green]{legiveis}[/green]")
    console.print(f"PDFs com OCR aplicado: [yellow]{ocr_aplicados}[/yellow]")
    console.print(f"Saída: [bold cyan]{pasta_saida}[/bold cyan]")


def pdf_legivel(pdf_path, min_chars=20):
    """Verifica se o PDF contém texto real (não apenas imagens)."""
    try:
        texto = extract_text(pdf_path)
        return len(texto.strip()) > min_chars
    except Exception:
        # Se der erro, tratamos como não legível (imagem)
        return False


def aplicar_ocr(pdf_path, pdf_saida, lang="por"):
    """
    Aplica OCR a um PDF (sem diretórios temporários do sistema).
    Cria arquivos intermediários em ./work_temp.
    """
    try:
        work_dir = os.path.join(os.path.dirname(pdf_saida), "work_temp")
        os.makedirs(work_dir, exist_ok=True)

        pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        os.environ["TESSDATA_PREFIX"] = r"C:\Program Files\Tesseract-OCR\tessdata"

        poppler_path = r"C:\poppler\poppler-24.08.0\Library\bin"
        if not os.path.exists(poppler_path):
            console.print(f"⚠️ [yellow]Poppler não encontrado em {poppler_path}[/yellow]")
            return False

        console.print(f"📄 [cyan]Convertendo páginas de:[/cyan] {os.path.basename(pdf_path)}")
        imagens = convert_from_path(pdf_path, dpi=300, poppler_path=poppler_path)

        writer = PdfWriter()
        console.print("🧠 Aplicando OCR nas páginas...")

        for i, img in enumerate(track(imagens, description="OCR em andamento")):
            # Salva a imagem temporária
            temp_img_path = os.path.join(work_dir, f"page_{i+1}.png")
            img.save(temp_img_path)

            # Gera PDF OCRizado diretamente a partir da imagem
            pdf_bytes = pytesseract.image_to_pdf_or_hocr(
                Image.open(temp_img_path),
                lang=lang,
                extension='pdf'
            )

            # Lê o PDF OCRizado e adiciona ao documento final
            ocr_page_path = os.path.join(work_dir, f"page_{i+1}_ocr.pdf")
            with open(ocr_page_path, "wb") as f:
                f.write(pdf_bytes)

            with open(ocr_page_path, "rb") as f:
                reader = PdfReader(f)
                for page in reader.pages:
                    writer.add_page(page)

        # Salva o PDF final OCRizado
        with open(pdf_saida, "wb") as out_pdf:
            writer.write(out_pdf)

        console.print(f"✅ [green]OCR concluído com sucesso →[/green] {pdf_saida}")
        return True

    except Exception as e:
        console.print(f"❌ [red]Erro ao aplicar OCR:[/red] {e}")
        return False

    finally:
        # Limpa os arquivos da pasta de trabalho
        for file in os.listdir(work_dir):
            try:
                os.remove(os.path.join(work_dir, file))
            except:
                pass




if __name__ == "__main__":
    zip_path = "entrada.zip"
    pasta_saida = "pdfs_legiveis"
    processar_zip(zip_path, pasta_saida)
