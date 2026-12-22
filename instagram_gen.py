import sys
import time
import logging
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# Configuração de Log: Isso cria o arquivo 'notoriuns_social.log' na sua pasta
logging.basicConfig(filename='notoriuns_social.log', level=logging.INFO, format='%(asctime)s - %(message)s')

def gerar_card(titulo, categoria, fonte):
    # Cria a arte com marca d'água noturna
    img = Image.new('RGB', (1080, 1080), color='#050505')
    d = ImageDraw.Draw(img)

    # Design cibernético
    d.rectangle([40, 40, 1040, 1040], outline='#00ffcc', width=6)
    d.text((80, 80), f"NOTORIUNS // {categoria.upper()}", fill='#00ffcc')
    
    # Quebra de texto simples
    texto = (titulo[:100] + '...') if len(titulo) > 100 else titulo
    d.text((80, 200), texto, fill='#ffffff')
    
    d.text((80, 950), f"FONTE: {fonte}", fill='#777777')
    
    # Geração de filename único usando carimbo de tempo de alta precisão
    filename = f"post_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.png"
    img.save(filename)
    
    # Mensagem de sucesso
    msg = f"[!] CARD GERADO: {filename} | TÍTULO: {titulo}"
    print(msg)
    
    # Grava no log (Sua garantia de execução)
    logging.info(msg)

if __name__ == '__main__':
    # Recebe os argumentos passados pelo app.py (titulo, categoria, fonte)
    if len(sys.argv) > 3:
        gerar_card(sys.argv[1], sys.argv[2], sys.argv[3])