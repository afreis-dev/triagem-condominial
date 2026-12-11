from lib.alerta_urgencia import montar_alerta_urgencia


def test_alerta_traz_condominio_resumo_e_link_da_ocorrencia():
    texto = montar_alerta_urgencia(
        "Residencial Primavera", "Vazamento\nna garagem", 142, "https://app.exemplo.com/",
    )

    assert texto == (
        "Alerta de urgência\n"
        "Condomínio: Residencial Primavera\n"
        "Resumo: Vazamento na garagem\n"
        "Abrir no app: https://app.exemplo.com/ocorrencia/142\n"
        "A decisão deve ser feita no app."
    )


def test_alerta_limita_resumo_longo():
    texto = montar_alerta_urgencia("Condomínio", "a" * 200, 15, "http://localhost:8080")

    resumo = texto.split("Resumo: ", 1)[1].split("\n", 1)[0]
    assert len(resumo) == 160
    assert resumo.endswith("...")
