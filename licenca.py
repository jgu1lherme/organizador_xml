class Licenca:
    def __init__(self, tipo):
        self.tipo = tipo.upper()

    @property
    def is_teste(self):
        return self.tipo == "TESTE"

    @property
    def is_full(self):
        return self.tipo == "FULL"

    @property
    def limite_arquivos(self):
        return 10 if self.is_teste else None

    @property
    def exige_cnpj(self):
        return self.is_teste

    @property
    def permite_background(self):
        return self.is_full

    @property
    def max_empresas(self):
        return 1 if self.is_teste else None
