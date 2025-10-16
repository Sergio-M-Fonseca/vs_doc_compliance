import os
import pytesseract
from pdf2image import convert_from_path
from rich.console import Console
from rich.progress import track
from pdfminer.high_level import extract_text
from PIL import Image
from PyPDF2 import PdfWriter, PdfReader
import unicodedata
import shutil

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

def normalizar_nome(texto):
    """
    Remove acentos e caracteres especiais, converte para MAIÚSCULAS
    e usa hífen (-) como separador.
    """
    # Normaliza o texto para a forma NFD (decomposição) e remove os diacríticos
    texto = unicodedata.normalize('NFKD', texto)
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    
    # Substitui caracteres específicos que podem causar problemas
    substituicoes = {
        ' ': '-',
        '/': '-',
        '\\': '-',
        ':': '-',
        '*': '',
        '?': '',
        '"': '',
        '<': '',
        '>': '',
        '|': '',
        'ç': 'C',
        'Ç': 'C',
        '_': '-'  # Garante que underscores também sejam convertidos para hífens
    }
    
    for char, substituicao in substituicoes.items():
        texto = texto.replace(char, substituicao)
    
    # Remove hífens múltiplos consecutivos
    while '--' in texto:
        texto = texto.replace('--', '-')
    
    # Remove hífens no início e fim
    texto = texto.strip('-')
    
    # Converte para MAIÚSCULAS
    texto = texto.lower()
    
    return texto

def pdf_legivel(pdf_path, min_chars=20):
    """Verifica se o PDF contém texto real (não apenas imagens)."""
    try:
        texto = extract_text(pdf_path)
        return len(texto.strip()) > min_chars
    except Exception:
        return False

def aplicar_ocr(pdf_path, pdf_saida, lang="por"):
    """Aplica OCR a um PDF e gera uma versão pesquisável."""
    # Cria uma pasta temporária única para este processo OCR
    import tempfile
    work_dir = tempfile.mkdtemp(prefix="ocr_temp_")
    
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
        # ELIMINA a pasta temporária após o uso
        try:
            shutil.rmtree(work_dir, ignore_errors=True)
        except Exception as e:
            console.print(f"⚠️ [yellow]Não foi possível remover pasta temporária: {e}[/yellow]")

def normalizar_estrutura_pastas(root_dir):
    """Normaliza recursivamente todos os nomes de pastas e arquivos."""
    # Primeiro normaliza as pastas (de baixo para cima)
    for root, dirs, files in os.walk(root_dir, topdown=False):
        # Normaliza pastas
        for dir_name in dirs:
            old_path = os.path.join(root, dir_name)
            nome_normalizado = normalizar_nome(dir_name)
            new_path = os.path.join(root, nome_normalizado)
            
            if old_path != new_path:
                try:
                    os.rename(old_path, new_path)
                    console.print(f"📁 [dim]Renomeando pasta: {dir_name} → {nome_normalizado}[/dim]")
                except Exception as e:
                    console.print(f"⚠️ [yellow]Erro ao renomear pasta {dir_name}: {e}[/yellow]")
    
    # Depois normaliza os arquivos
    for root, dirs, files in os.walk(root_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                old_path = os.path.join(root, file)
                nome_base, extensao = os.path.splitext(file)
                nome_normalizado = normalizar_nome(nome_base) + extensao.lower()
                new_path = os.path.join(root, nome_normalizado)
                
                if old_path != new_path:
                    try:
                        os.rename(old_path, new_path)
                        console.print(f"📄 [dim]Renomeando arquivo: {file} → {nome_normalizado}[/dim]")
                    except Exception as e:
                        console.print(f"⚠️ [yellow]Erro ao renomear {file}: {e}[/yellow]")

def processar_pasta_entrada(pasta_entrada="ENTRADA", pasta_saida="SAIDA", lang="por"):
    """
    Processa a pasta ENTRADA com subpastas, aplicando OCR quando necessário
    e mantendo a estrutura de diretórios na pasta SAIDA.
    """
    # Verifica se a pasta de entrada existe
    if not os.path.exists(pasta_entrada):
        console.print(f"❌ [red]Pasta de entrada '{pasta_entrada}' não encontrada![/red]")
        return
    
    # Cria pasta de saída se não existir
    os.makedirs(pasta_saida, exist_ok=True)
    
    # Cria uma cópia temporária da estrutura para normalizar nomes
    import tempfile
    temp_dir = tempfile.mkdtemp(prefix="processamento_")
    
    try:
        console.print(f"📁 [cyan]Copiando estrutura de '{pasta_entrada}' para processamento...[/cyan]")
        shutil.copytree(pasta_entrada, temp_dir, dirs_exist_ok=True)
        
        # Normaliza nomes de pastas e arquivos na cópia temporária
        console.print("🔄 [cyan]Normalizando nomes de pastas e arquivos...[/cyan]")
        normalizar_estrutura_pastas(temp_dir)
        
        total_pdfs = legiveis = ocr_aplicados = 0
        
        # Processa todos os PDFs na estrutura temporária
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                if not file.lower().endswith(".pdf"):
                    continue
                    
                total_pdfs += 1
                pdf_path = os.path.join(root, file)
                
                # Calcula o caminho relativo para manter a estrutura
                rel_path = os.path.relpath(root, temp_dir)
                
                if rel_path == ".":
                    # Arquivo na raiz
                    destino_dir = pasta_saida
                else:
                    # Mantém a estrutura de pastas
                    destino_dir = os.path.join(pasta_saida, rel_path)
                
                os.makedirs(destino_dir, exist_ok=True)
                destino_path = os.path.join(destino_dir, file)
                
                caminho_completo = os.path.join(rel_path, file) if rel_path != "." else file
                console.print(f"\n📄 [white]Processando:[/white] {caminho_completo}")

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
        console.print(f"Pasta de saída: [bold cyan]{pasta_saida}[/bold cyan]")
        
    finally:
        # ELIMINA a pasta temporária após o uso
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
            console.print(f"🧹 [dim]Pasta temporária removida: {temp_dir}[/dim]")
        except Exception as e:
            console.print(f"⚠️ [yellow]Não foi possível remover pasta temporária: {e}[/yellow]")

if __name__ == "__main__":
    # Configurações
    PASTA_ENTRADA = "ENTRADA"
    PASTA_SAIDA = "SAIDA"
    IDIOMA_OCR = "por"  # Português
    
    console.rule("[bold green]PROCESSADOR DE PDFS COM OCR[/bold green]")
    console.print(f"📁 ENTRADA: {PASTA_ENTRADA}")
    console.print(f"📁 SAIDA: {PASTA_SAIDA}")
    console.print(f"🌐 IDIOMA OCR: {IDIOMA_OCR}")
    console.rule()
    
    processar_pasta_entrada(PASTA_ENTRADA, PASTA_SAIDA, IDIOMA_OCR)