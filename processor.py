import os
import shutil
import re
import xml.etree.ElementTree as ET
from datetime import datetime


class XMLParser:
    @staticmethod
    def strip_namespace(tag):
        return tag.split("}", 1)[1] if "}" in tag else tag

    @staticmethod
    def normalizar_xml(caminho):
        try:
            tree = ET.parse(caminho)
            root = tree.getroot()
            for elem in root.iter():
                elem.tag = XMLParser.strip_namespace(elem.tag)
            return root
        except Exception:
            return None

    @staticmethod
    def get_text(element, tag):
        if element is None:
            return ""
        found = element.find(f".//{tag}")
        return found.text.strip() if found is not None and found.text else ""

    @staticmethod
    def parse_data(data_str):
        if not data_str:
            return datetime.now()
        data_str = str(data_str).strip()[:19]
        formatos = ["%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%Y%m%d"]
        for fmt in formatos:
            try:
                return datetime.strptime(data_str, fmt)
            except ValueError:
                pass
        return datetime.now()

    @staticmethod
    def extrair_dados(caminho):
        root = XMLParser.normalizar_xml(caminho)
        if root is None:
            return None, "ERRO_XML"

        if (
            root.tag in ("procEventoNFe", "procInutNFe")
            or root.find(".//infEvento") is not None
        ):
            data = XMLParser.parse_data(
                XMLParser.get_text(root, "dhEvento")
                or XMLParser.get_text(root, "dhRecbto")
            )
            return {
                "categoria": "Eventos_Fiscais",
                "data": data,
                "emit_cnpj": XMLParser.get_text(root, "CNPJ"),
                "emit_nome": "Evento Fiscal",
            }, None

        inf_nfe = root.find(".//infNFe")
        if inf_nfe is not None:
            emit = inf_nfe.find("emit")
            return {
                "categoria": "Produtos",
                "data": XMLParser.parse_data(
                    XMLParser.get_text(inf_nfe, "dhEmi")
                    or XMLParser.get_text(inf_nfe, "dEmi")
                ),
                "emit_cnpj": XMLParser.get_text(emit, "CNPJ"),
                "emit_nome": XMLParser.get_text(emit, "xNome"),
            }, None

        nfse = root.find(".//InfNfse") or root.find(".//infDPS") or root.find(".//Nfse")
        if nfse is not None:
            prest = nfse.find(".//Prestador") or nfse.find(".//prest")
            return {
                "categoria": "Servicos",
                "data": XMLParser.parse_data(
                    XMLParser.get_text(nfse, "dhEmi")
                    or XMLParser.get_text(nfse, "DataEmissao")
                ),
                "emit_cnpj": XMLParser.get_text(prest, "CNPJ")
                or XMLParser.get_text(prest, "Cnpj"),
                "emit_nome": XMLParser.get_text(prest, "RazaoSocial")
                or XMLParser.get_text(prest, "xNome"),
            }, None

        cte = root.find(".//infCte")
        if cte is not None:
            emit = cte.find("emit")
            return {
                "categoria": "Transporte",
                "data": XMLParser.parse_data(XMLParser.get_text(cte, "dhEmi")),
                "emit_cnpj": XMLParser.get_text(emit, "CNPJ"),
                "emit_nome": XMLParser.get_text(emit, "xNome"),
            }, None

        return None, "DESCONHECIDO"

    @staticmethod
    def xml_contem_cnpj(caminho, cnpj_alvo):
        dados, erro = XMLParser.extrair_dados(caminho)
        if erro or not dados:
            return False
        cnpj_alvo = re.sub(r"\D", "", cnpj_alvo)
        return cnpj_alvo == re.sub(r"\D", "", dados.get("emit_cnpj", ""))

    @staticmethod
    def contar_cnpj_na_pasta(pasta, cnpj_alvo):
        return sum(
            1
            for f in os.listdir(pasta)
            if f.lower().endswith(".xml")
            and XMLParser.xml_contem_cnpj(os.path.join(pasta, f), cnpj_alvo)
        )


def processar_xml(caminho_xml, pasta_destino, estatisticas=None, modo="move"):
    """
    FunÃ§Ã£o central de organizaÃ§Ã£o.
    Funciona igual para Manual e AutomÃ¡tico.
    """
    if estatisticas is None:
        from collections import defaultdict

        estatisticas = defaultdict(int)

    dados, erro = XMLParser.extrair_dados(caminho_xml)
    nome_arquivo = os.path.basename(caminho_xml)

    if erro:
        pasta_erro = os.path.join(pasta_destino, "XML_COM_ERRO")
        os.makedirs(pasta_erro, exist_ok=True)
        shutil.copy2(caminho_xml, os.path.join(pasta_erro, nome_arquivo))
        estatisticas["erros"] += 1
        return

    categoria = dados["categoria"]
    cnpj = re.sub(r"\D", "", dados.get("emit_cnpj", ""))
    nome_empresa = re.sub(
        r'[<>:"/\\|?*]', "", dados.get("emit_nome", "Empresa")
    ).strip()
    data = dados["data"]

    caminho_final = os.path.join(
        pasta_destino,
        f"{nome_empresa} - {cnpj}" if cnpj else "SEM_CNPJ",
        categoria,
        str(data.year),
        f"{data.month:02d}",
    )

    os.makedirs(caminho_final, exist_ok=True)

    destino_final = os.path.join(caminho_final, nome_arquivo)

    if modo == "copy":
        shutil.copy2(caminho_xml, destino_final)
    else:
        shutil.move(caminho_xml, destino_final)
    estatisticas[categoria] += 1
