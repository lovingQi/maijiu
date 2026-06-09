"""人设实例抽样 [S2 · Checklist #14]

按性格权重随机抽样，生成一次陪练用的客户实例（场景 × 性格 × 初始状态）。
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from app.persona.catalog import PERSONALITIES, SCENES, PersonalityVariant, Scene

_SURNAMES = ["王", "李", "张", "刘", "陈", "赵", "黄", "周", "吴", "徐"]


@dataclass
class PersonaInstance:
    scene: Scene
    personality: PersonalityVariant
    display_name: str
    initial_state: dict  # {trust, emotion, purchase_intent}

    def to_dict(self) -> dict:
        return {
            "scene": self.scene.key,
            "scene_name": self.scene.name,
            "personality": self.personality.key,
            "personality_name": self.personality.name,
            "display_name": self.display_name,
            "initial_state": self.initial_state,
        }


def _weighted_choice(rng: random.Random) -> PersonalityVariant:
    variants = list(PERSONALITIES.values())
    weights = [v.sample_weight for v in variants]
    return rng.choices(variants, weights=weights, k=1)[0]


def sample_persona(scene_key: str | None = None, seed: int | None = None) -> PersonaInstance:
    rng = random.Random(seed)
    if scene_key and scene_key in SCENES:
        scene = SCENES[scene_key]
    else:
        scene = rng.choice(list(SCENES.values()))
    personality = _weighted_choice(rng)
    display_name = rng.choice(_SURNAMES) + ("先生" if rng.random() < 0.6 else "女士")
    return PersonaInstance(
        scene=scene,
        personality=personality,
        display_name=display_name,
        initial_state={
            "trust": personality.init_trust,
            "emotion": personality.init_emotion,
            "purchase_intent": personality.init_purchase_intent,
            "objection_stack": [],
        },
    )
