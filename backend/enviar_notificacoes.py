import logging
import os
import time
from contextlib import closing

from lib.conexao import conectar
from lib.notificacoes import enviar_proxima
from lib.avisos_morador import enviar_proximo_aviso

INTERVALO = 5
CONFIGURACAO = ("EVOLUTION_API_URL", "EVOLUTION_INSTANCE", "EVOLUTION_API_KEY")


def enviar_pendentes():
    """Envia os avisos pendentes até não sobrar nenhum pronto para sair."""
    with closing(conectar()) as conexao:
        while True:
            responsavel = enviar_proxima(conexao)
            morador = enviar_proximo_aviso(conexao)
            if not responsavel and not morador:
                break


def main():
    """Procura avisos pendentes a cada 5 segundos e envia pelo WhatsApp."""
    faltando = [nome for nome in CONFIGURACAO if not os.getenv(nome, "").strip()]
    if faltando:
        raise SystemExit(f"Configure no .env: {', '.join(faltando)}")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("envio de avisos ligado")
    while True:
        try:
            enviar_pendentes()
        except Exception:
            logging.exception("falha no envio dos avisos, nova tentativa em %s segundos", INTERVALO)
        time.sleep(INTERVALO)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
