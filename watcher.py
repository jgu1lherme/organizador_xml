import os
import time
from threading import Thread


def arquivo_estavel(caminho, tentativas=3, intervalo=1):
    """
    Verifica se o arquivo parou de crescer.
    Retorna True se o tamanho não mudar entre verificações.
    """
    tamanho_anterior = -1

    for _ in range(tentativas):
        try:
            tamanho_atual = os.path.getsize(caminho)
        except OSError:
            return False

        if tamanho_atual == tamanho_anterior:
            return True

        tamanho_anterior = tamanho_atual
        time.sleep(intervalo)

    return False


class FolderWatcher(Thread):
    def __init__(self, pasta_origem, callback):
        super().__init__(daemon=True)
        self.pasta_origem = pasta_origem
        self.callback = callback
        self.running = True
        self.processados = set()

    def stop(self):
        self.running = False

    def run(self):
        while self.running:
            try:
                for arq in os.listdir(self.pasta_origem):
                    if not arq.lower().endswith(".xml"):
                        continue

                    caminho = os.path.join(self.pasta_origem, arq)

                    if caminho in self.processados:
                        continue

                    # Só processa se o arquivo estiver estável
                    if not arquivo_estavel(caminho):
                        continue

                    self.processados.add(caminho)
                    self.callback(caminho)

            except Exception:
                pass

            # Intervalo do watcher
            time.sleep(2)

    def stop(self):
        self.running = False
