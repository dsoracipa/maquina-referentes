"""Guiones fieles al formato del referente (qué se ve y qué se oye)."""
import json

import pytest

from app.gemini_client import GeminiQuotaExhausted
from app.llm_steps import (
    GeminiScriptJudge, GeminiScriptWriter, GeminiVideoAnalyzer,
    cambia_formato_sin_explicar, inventa_persona_hablando,
)
from app.models import Script, VideoAnalysis
from scripts.regen_scripts import regen_rows
from tests.fakes import make_candidate

c = make_candidate("curl", 1_384_125, 50_847)

ANIM_3D = {"tipo_visual": "animacion_3d", "hay_persona_hablando": False, "audio": "voz_en_off",
           "musica": {"tipo": "electrónica", "ritmo": "medio"}, "ritmo_de_cortes": 4,
           "elementos_visuales_clave": ["contador 1-5", "flechas"]}
ANIM_2D = {**ANIM_3D, "tipo_visual": "animacion_2d"}
ADAPT_2D = {"se_mantiene": "voz en off", "cambia": "3D por 2D", "por_que": "sin animador 3D"}
A_CAMARA = {"tipo_visual": "persona_a_camara", "hay_persona_hablando": True, "audio": "voz_a_camara"}


def analysis(formato):
    return VideoAnalysis(summary="5 errores del curl", hook="5 errores", transcript="uno, levantar...",
                         beats=[{"timestamp": "0:00", "lo_que_se_ve": "modelo 3D", "lo_que_se_oye": "voz en off"}],
                         why_it_worked=["animaciones 3D muy claras para explicar biomecánica"],
                         formato=formato)


def script_body(formato, ve="Animación del brazo con flecha", oye="Voz en off: uno...", adapt=None, **kw):
    body = {"formato": formato, "hook": "h", "cta": "ven",
            "desarrollo": [{"beat": "1", "lo_que_se_ve": ve, "lo_que_se_oye": oye,
                            "texto_en_pantalla": "1", "duracion_seg": 5}],
            "adaptacion_formato": adapt or {"se_mantiene": "todo", "cambia": "nada", "por_que": "-"}}
    body.update(kw)
    return json.dumps(body)


class SeqClient:
    """Devuelve respuestas en orden y guarda cada llamada (método, url, prompt)."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def _next(self):
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def generate_text(self, model, prompt, json_mode=False):
        self.calls.append(("text", None, prompt))
        return self._next()

    def generate_from_youtube(self, model, url, prompt, json_mode=False):
        self.calls.append(("video", url, prompt))
        return self._next()


# ---- analizador ----

def test_analizador_pide_y_guarda_formato_y_beats_ve_oye():
    raw = json.dumps({"summary": "s", "formato": ANIM_3D,
                      "beats": [{"timestamp": "0:00", "duracion_seg": 2, "lo_que_se_ve": "v", "lo_que_se_oye": "o"}]})
    client = SeqClient(raw)
    a = GeminiVideoAnalyzer(client, "m").analyze(c)
    assert a.formato["tipo_visual"] == "animacion_3d" and a.formato["hay_persona_hablando"] is False
    assert a.beats[0]["lo_que_se_ve"] == "v"
    prompt = client.calls[0][2]
    for k in ("tipo_visual", "hay_persona_hablando", "ritmo_cortes", "cortes_por_10s", "elementos_visuales_clave",
              "lo_que_se_ve", "lo_que_se_oye", "duracion_seg"):
        assert k in prompt


def test_analizador_formato_no_dict_queda_vacio():
    a = GeminiVideoAnalyzer(SeqClient(json.dumps({"summary": "s", "formato": "3d"})), "m").analyze(c)
    assert a.formato == {}


# ---- guionista ----

def test_guionista_recibe_analisis_completo_y_el_video():
    client = SeqClient(script_body(ANIM_2D, adapt=ADAPT_2D))
    s = GeminiScriptWriter(client, "m").write(c, analysis(ANIM_3D))
    kind, url, prompt = client.calls[0]
    assert kind == "video" and url == c.url
    for k in ("formato", "why_it_worked", "transcript", "beats", "animaciones 3D", "adaptacion_formato"):
        assert k in prompt
    assert "NADIE HABLA EN PANTALLA" in prompt
    assert "NO puede ser animacion_3d" in prompt
    assert s.formato["tipo_visual"] == "animacion_2d" and s.adaptacion_formato["cambia"] == "3D por 2D"
    assert s.desarrollo[0]["lo_que_se_ve"]


def test_guionista_sin_video_usa_texto():
    client = SeqClient(script_body(ANIM_2D, adapt=ADAPT_2D))
    GeminiScriptWriter(client, "m", with_video=False).write(c, analysis(ANIM_3D))
    assert client.calls[0][0] == "text"


def test_guion_3d_reintenta_y_si_sigue_en_3d_lo_devuelve():
    client = SeqClient(script_body(ANIM_3D), script_body(ANIM_3D))
    s = GeminiScriptWriter(client, "m").write(c, analysis(ANIM_3D))
    assert len(client.calls) == 2 and "no puede producir animación 3D" in client.calls[1][2]
    assert s.formato["tipo_visual"] == "animacion_3d"   # se guarda; el juez lo tumba


def test_sin_persona_hablando_reintenta_y_corrige():
    malo = script_body(ANIM_2D, ve="Plano medio en la zona de rack, entrenador hablando a cámara", adapt=ADAPT_2D)
    bueno = script_body(ANIM_2D, adapt=ADAPT_2D)
    client = SeqClient(malo, bueno)
    s = GeminiScriptWriter(client, "m").write(c, analysis(ANIM_3D))
    assert len(client.calls) == 2
    assert "NADIE habla en pantalla" in client.calls[1][2]
    assert "hablando a cámara" not in s.desarrollo[0]["lo_que_se_ve"]


def test_sin_persona_hablando_dos_veces_lanza():
    malo = script_body({**ANIM_2D, "hay_persona_hablando": True}, adapt=ADAPT_2D)
    with pytest.raises(ValueError, match="persona hablando"):
        GeminiScriptWriter(SeqClient(malo, malo), "m").write(c, analysis(ANIM_3D))


def test_original_con_persona_hablando_permite_hablar_a_camara():
    body = script_body(A_CAMARA, ve="Entrenador hablando a cámara en el rack", oye="voz a cámara")
    client = SeqClient(body)
    s = GeminiScriptWriter(client, "m").write(c, analysis(A_CAMARA))
    assert len(client.calls) == 1 and s.formato["hay_persona_hablando"] is True
    assert "NADIE HABLA EN PANTALLA" not in client.calls[0][2]


@pytest.mark.parametrize("texto,esperado", [
    ("Entrenador hablando a cámara", True),
    ("Coach explica directamente a la cámara", True),
    ("Nadie habla a cámara, solo la animación", False),
    ("Animación 3D del bíceps con flechas", False),
])
def test_detector_persona_a_camara(texto, esperado):
    s = Script(hook="h", cta="c", formato={"hay_persona_hablando": False},
               desarrollo=[{"lo_que_se_ve": texto}])
    assert inventa_persona_hablando(analysis(ANIM_3D), s) is esperado


def test_analisis_viejo_sin_formato_no_aplica_regla():
    s = Script(hook="h", cta="c", desarrollo=[{"toma": "entrenador hablando a cámara"}])
    assert inventa_persona_hablando(analysis({}), s) is False
    assert cambia_formato_sin_explicar(analysis({}), s) is False


# ---- juez ----

def test_juez_recibe_formato_y_why_it_worked():
    client = SeqClient(json.dumps({"score": 9, "comentario": "ok"}))
    s = Script(hook="h", cta="c", desarrollo=[{}],
               formato={**ANIM_3D, "tipo_visual": "animacion_2d"},
               adaptacion_formato={"se_mantiene": "voz en off", "cambia": "3D por 2D", "por_que": "sin animador 3D"})
    score, _ = GeminiScriptJudge(client, "m").score(c, analysis(ANIM_3D), s)
    prompt = client.calls[0][2]
    assert score == 9
    assert "FIDELIDAD DE FORMATO" in prompt and "animacion_3d" in prompt and "biomecánica" in prompt


def test_juez_tumba_cambio_de_formato_sin_explicar():
    s = Script(hook="h", cta="c", desarrollo=[{}],
               formato=A_CAMARA, adaptacion_formato={"se_mantiene": "", "cambia": "nada", "por_que": ""})
    score, comment = GeminiScriptJudge(SeqClient(json.dumps({"score": 9})), "m").score(c, analysis(ANIM_3D), s)
    assert score <= 3 and "Fidelidad de formato" in comment


def test_juez_acepta_cambio_explicado():
    s = Script(hook="h", cta="c", desarrollo=[{}],
               formato={"tipo_visual": "grabacion_de_pantalla", "hay_persona_hablando": False, "audio": "voz_en_off"},
               adaptacion_formato={"se_mantiene": "voz en off, contador 1-5", "cambia": "3D por app gratis",
                                   "por_que": "un gym no tiene animador 3D"})
    score, _ = GeminiScriptJudge(SeqClient(json.dumps({"score": 8})), "m").score(c, analysis(ANIM_3D), s)
    assert score == 8


def test_juez_tumba_guion_3d_que_un_gym_no_puede_grabar():
    s = Script(hook="h", cta="c", desarrollo=[{}], formato=dict(ANIM_3D),
               adaptacion_formato={"se_mantiene": "todo", "cambia": "nada", "por_que": "igual"})
    score, comment = GeminiScriptJudge(SeqClient(json.dumps({"score": 10})), "m").score(c, analysis(ANIM_3D), s)
    assert score <= 3 and "animación 3D" in comment


def test_juez_caido_igual_aplica_regla_de_formato():
    s = Script(hook="h", cta="c", desarrollo=[{}], formato=A_CAMARA)
    score, _ = GeminiScriptJudge(SeqClient(RuntimeError("500")), "m").score(c, analysis(ANIM_3D), s)
    assert score <= 3


# ---- regen ----

def _row(vid, formato=None):
    return {"platform": "youtube", "video_id": vid, "url": f"https://www.youtube.com/watch?v={vid}",
            "account": "a", "channel_id": "UC", "title": vid, "published_at": None,
            "duration_seconds": 30, "views": 600_000, "likes": 40_000, "niche_reason": "ok",
            "analysis": {"summary": "s", **({"formato": formato, "rasgos": {"tono": "humor"}} if formato else {})}}


class Analyzer:
    def __init__(self, quota_on=()):
        self.quota_on, self.calls = quota_on, []

    def analyze(self, cand):
        self.calls.append(cand.video_id)
        if cand.video_id in self.quota_on:
            raise GeminiQuotaExhausted("cuota")
        return analysis(ANIM_3D)


def test_regen_conserva_fila_si_falla_el_guion_y_salta_los_hechos():
    saved = {}

    def write(cand, a):
        if cand.video_id == "b":
            raise ValueError("guion incompleto")
        return Script(hook="h", cta="c", desarrollo=[{}])

    rows = [_row("a"), _row("b"), _row("hecho", ANIM_3D)]
    out = regen_rows(rows, Analyzer(), write, lambda ref: saved.__setitem__(ref.candidate.video_id, ref))
    assert set(saved) == {"a"}                       # b falló: no se toca; "hecho" se salta
    assert out["rehechos"] == 1 and out["fallidos"] == 1 and out["saltados"] == 1
    assert saved["a"].niche_reason == "ok" and saved["a"].analysis.formato["tipo_visual"] == "animacion_3d"


def test_regen_para_con_cuota_agotada():
    an = Analyzer(quota_on=("b",))
    out = regen_rows([_row("a"), _row("b"), _row("c")], an,
                     lambda cand, a: Script(hook="h", cta="c", desarrollo=[{}]), lambda ref: None)
    assert an.calls == ["a", "b"] and out["cuota_agotada"] and out["rehechos"] == 1
