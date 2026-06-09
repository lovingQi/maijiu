"""SQLAlchemy 声明式基类。各模块的 ORM 模型继承自此 Base。"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
