import uuid
import time
import random
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def generate_uuid_v7() -> str:
    ts = int(time.time() * 1000)
    rand_bits = random.getrandbits(80)
    ts_hex = f"{ts:012x}"[:12].zfill(12)
    rand_hex = f"{rand_bits:020x}"[:20].zfill(20)
    return f"{ts_hex[:8]}-{ts_hex[8:12]}-7{rand_hex[0:3]}-{rand_hex[3:7]}-{rand_hex[7:]}"


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(String(36), primary_key=True, default=generate_uuid_v7)
    name = Column(String(100), nullable=False)
    gender = Column(String(20), nullable=True)
    gender_probability = Column(Float, nullable=True)
    sample_size = Column(Integer, nullable=True)
    age = Column(Integer, nullable=True)
    age_group = Column(String(20), nullable=True)
    country_id = Column(String(10), nullable=True)
    country_probability = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "gender": self.gender,
            "gender_probability": self.gender_probability,
            "sample_size": self.sample_size,
            "age": self.age,
            "age_group": self.age_group,
            "country_id": self.country_id,
            "country_probability": self.country_probability,
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
        }