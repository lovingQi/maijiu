from app.persona.catalog import PERSONALITIES, SCENES
from app.persona.sampler import sample_persona


def test_sample_deterministic_with_seed():
    p1 = sample_persona(seed=42)
    p2 = sample_persona(seed=42)
    assert p1.personality.key == p2.personality.key
    assert p1.scene.key == p2.scene.key
    assert p1.display_name == p2.display_name


def test_sampled_keys_valid():
    p = sample_persona(seed=1)
    assert p.personality.key in PERSONALITIES
    assert p.scene.key in SCENES


def test_initial_state_keys():
    p = sample_persona(scene_key="store_reception", seed=7)
    assert p.scene.key == "store_reception"
    st = p.initial_state
    for k in ("trust", "emotion", "purchase_intent", "objection_stack"):
        assert k in st


def test_three_personalities_exist():
    assert len(PERSONALITIES) == 3
