from agent_brain import LiveTradingVisionAgent
from agent_config import AgentConfig
from vision.models import Candle


class DummySignal:
    label = "UP"
    up_probability = 0.70
    down_probability = 0.30
    confidence = 0.80
    agreement = 0.75
    horizon_seconds = 30
    reasons = ["CI_TEST"]
    no_trade_reasons = []
    components = []
    diagnostics = {}


candles = [
    Candle(
        x_center=i * 20,
        body_left=i * 20 - 3,
        body_right=i * 20 + 3,
        body_top=40,
        body_bottom=60,
        high=35,
        low=65,
        open_px=100 + i,
        close_px=100.2 + i,
        bullish=True,
        body_pixels=100,
        confidence=0.95,
    )
    for i in range(15)
]

agent = LiveTradingVisionAgent(AgentConfig())
state = agent.update_context(
    chart_locked=True,
    chart_confidence=0.95,
    candles=candles,
    tracking_stability=0.80,
    current_track_id=14,
    signal=DummySignal(),
    horizon_seconds=30,
)

assert state.prediction in {"UP", "NO TRADE"}
assert 0.0 <= state.up_probability <= 1.0
assert 0.0 <= state.down_probability <= 1.0

print("AI AGENT MEMORY/GATE TEST OK")
