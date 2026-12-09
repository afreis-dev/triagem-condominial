import re

from lib.dominio import texto


def formatar_celular(celular):
    """Devolve o celular no formato (DD) NNNNN-NNNN, ou None se não tiver 10 ou 11 dígitos."""
    digitos = re.sub(r"[\s()\-]", "", texto(celular) or "")
    if not re.fullmatch(r"[0-9]{10,11}", digitos):
        return None
    return f"({digitos[:2]}) {digitos[2:-4]}-{digitos[-4:]}"


def confirmar_celular(cursor, condominio_id, papel, informado=None):
    """Confere o celular que vai receber o aviso do delegar e guarda no responsável o número novo."""
    cursor.execute(
        "SELECT id, celular FROM responsaveis WHERE condominio_id = %s AND papel = %s",
        (condominio_id, papel),
    )
    responsavel_id, cadastrado = cursor.fetchone()
    celular = cadastrado if informado is None else informado
    if texto(celular) is None:
        return {"ok": False, "erros": {"celular": "Informe o celular"}}
    formatado = formatar_celular(celular)
    if formatado is None:
        return {"ok": False, "erros": {"celular": "Celular deve ter 10 ou 11 dígitos"}}
    if informado is not None and formatado != cadastrado:
        cursor.execute("UPDATE responsaveis SET celular = %s WHERE id = %s", (formatado, responsavel_id))
    return {"ok": True, "celular": formatado}
