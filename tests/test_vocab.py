"""Vocabulario controlado: valores fijos, 'otro' + detalle, nunca texto libre en el campo."""
import json

from app.llm_steps import GeminiVideoAnalyzer
from app.vocab import FORMATO, RASGOS, normalizar_formato, normalizar_formato_guion, normalizar_rasgos
from tests.fakes import make_candidate


def test_valores_validos_con_acentos_y_espacios_se_normalizan():
    f = normalizar_formato({"tipo_visual": "Animación 3D", "audio": "voz en off", "ritmo_cortes": "Rápido",
                            "hay_persona_hablando": "no", "musica": {"tipo": "trap", "ritmo": "medio"},
                            "ritmo_de_cortes": 4})
    assert f["tipo_visual"] == "animacion_3d" and f["audio"] == "voz_en_off" and f["ritmo_cortes"] == "rapido"
    assert f["hay_persona_hablando"] is False
    assert f["musica_ritmo"] == "medio" and f["musica_tipo"] == "trap" and f["cortes_por_10s"] == 4.0


def test_valor_desconocido_es_otro_con_detalle():
    f = normalizar_formato({"tipo_visual": "stop motion con plastilina"})
    assert f["tipo_visual"] == "otro" and f["tipo_visual_detalle"] == "stop motion con plastilina"
    r = normalizar_rasgos({"tono": "otro", "tono_detalle": "nostálgico", "tema": "nutrición"})
    assert r["tono"] == "otro" and r["tono_detalle"] == "nostálgico"
    assert r["tema"] == "nutricion"


def test_campo_faltante_es_otro_y_todos_los_campos_existen():
    r = normalizar_rasgos({"tipo_gancho": "lista numerada"})
    assert r["tipo_gancho"] == "lista_numerada"
    assert set(RASGOS) <= set(r) and r["estructura"] == "otro"


def test_cada_valor_guardado_esta_en_su_lista():
    f = normalizar_formato({"tipo_visual": "x", "audio": "solo música", "estilo_texto_pantalla": "?"})
    for campo, opciones in FORMATO.items():
        assert f[campo] in opciones


def test_elementos_visuales_alias_y_otro():
    f = normalizar_formato({"tipo_visual": "b_roll", "elementos_visuales_clave":
                            ["Flechas", "X roja / check verde", "cámara lenta", "confeti"]})
    assert f["elementos_visuales_clave"] == ["camara_lenta", "flechas", "otro", "x_y_check"]
    assert f["elementos_visuales_detalle"] == "confeti"


def test_sin_formato_queda_vacio():
    assert normalizar_formato(None) == {} and normalizar_formato({}) == {} and normalizar_rasgos("x") == {}


def test_formato_guion_solo_campos_comparables():
    g = normalizar_formato_guion({"tipo_visual": "demostración", "audio": "voz_en_off",
                                  "hay_persona_hablando": False, "extra": 1})
    assert g == {"tipo_visual": "demostracion", "audio": "voz_en_off", "hay_persona_hablando": False}


class _Client:
    def __init__(self, raw):
        self.raw, self.prompt = raw, ""

    def generate_from_youtube(self, model, url, prompt, json_mode=False):
        self.prompt = prompt
        return self.raw


def test_analizador_guarda_rasgos_validados_y_pide_las_opciones():
    raw = json.dumps({"summary": "s", "formato": {"tipo_visual": "animacion_3d"},
                      "rasgos": {"tipo_gancho": "error_comun", "estructura": "lista", "tipo_cta": "seguir",
                                 "tono": "educativo", "tema": "errores", "zona_corporal": "brazo"}})
    client = _Client(raw)
    a = GeminiVideoAnalyzer(client, "m").analyze(make_candidate("v", 1, 1))
    assert a.rasgos == {"tipo_gancho": "error_comun", "estructura": "lista", "tipo_cta": "seguir",
                        "tono": "educativo", "tema": "errores", "zona_corporal": "brazo"}
    assert "mito_vs_realidad" in client.prompt and "lento|medio|rapido|otro" in client.prompt
    assert '"otro"' in client.prompt
