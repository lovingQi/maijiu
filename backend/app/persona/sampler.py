"""人设实例抽样 [S2 · Checklist #14]

按性格权重随机抽样，生成一次陪练用的客户实例（场景 × 性格 × 初始状态）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from app.persona import registry
from app.persona.catalog import PersonalityVariant, Scene

_SURNAMES = ["王", "李", "张", "刘", "陈", "赵", "黄", "周", "吴", "徐"]
_ES_MALE_NAMES = ["Carlos", "José", "Antonio", "Juan", "Miguel"]
_ES_FEMALE_NAMES = ["María", "Lucía", "Carmen", "Sofía", "Elena"]


@dataclass
class PersonaInstance:
    scene: Scene
    personality: PersonalityVariant
    display_name: str
    gender: str  # male / female
    language: str  # zh / es
    initial_state: dict  # {trust, emotion, purchase_intent}

    def to_dict(self) -> dict:
        return {
            "scene": self.scene.key,
            "scene_name": self.scene.name,
            "personality": self.personality.key,
            "personality_name": self.personality.name,
            "display_name": self.display_name,
            "gender": self.gender,
            "language": self.language,
            "initial_state": self.initial_state,
        }


def _weighted_choice(rng: random.Random) -> PersonalityVariant:
    variants = registry.active_personalities()
    weights = [v.sample_weight for v in variants]
    return rng.choices(variants, weights=weights, k=1)[0]


def sample_persona(
    scene_key: str | None = None,
    seed: int | None = None,
    language: str = "zh",
    personality_key: str | None = None,
) -> PersonaInstance:
    rng = random.Random(seed)
    scene = registry.get_scene(scene_key) if scene_key else None
    if scene is None:
        scene = rng.choice(registry.active_scenes())
    personality = registry.get_personality(personality_key) if personality_key else None
    if personality is None:
        personality = _weighted_choice(rng)
    lang = "es" if language == "es" else "zh"
    gender = "male" if rng.random() < 0.6 else "female"
    if lang == "es":
        display_name = rng.choice(_ES_MALE_NAMES if gender == "male" else _ES_FEMALE_NAMES)
    else:
        display_name = rng.choice(_SURNAMES) + ("先生" if gender == "male" else "女士")
    return PersonaInstance(
        scene=scene,
        personality=personality,
        display_name=display_name,
        gender=gender,
        language=lang,
        initial_state={
            "trust": personality.init_trust,
            "emotion": personality.init_emotion,
            "purchase_intent": personality.init_purchase_intent,
            "objection_stack": [],
        },
    )
