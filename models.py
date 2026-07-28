import os
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker

# Database Setup
DB_PATH = "sqlite:///./database.db"
engine = create_engine(DB_PATH, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
class BatchHistory(Base):
    __tablename__ = "batch_history"

    id = Column(Integer, primary_key=True, index=True)
    batch_seq_num = Column(Integer, unique=True, index=True, nullable=False)
    file_name = Column(String(255), nullable=False)
    record_count = Column(Integer, nullable=False)
    status = Column(String(50), default="GENERATED")  # GENERATED, SUBMITTED, PROCESSED
    created_at = Column(DateTime, default=datetime.utcnow)

class CustomerRecord(Base):
    __tablename__ = "customer_records"

    id = Column(Integer, primary_key=True, index=True)
    batch_seq_num = Column(Integer, nullable=True)
    cust_id = Column(String(100), index=True)
    full_name = Column(String(255))
    first_name = Column(String(100))
    middle_name = Column(String(100))
    last_name = Column(String(100))
    gender = Column(String(10))
    dob = Column(String(20))
    pan = Column(String(20))
    address_line1 = Column(String(100))
    address_line2 = Column(String(100))
    address_line3 = Column(String(100))
    pincode = Column(String(10))
    state = Column(String(10))
    mobile = Column(String(20))
    email = Column(String(100))
    status = Column(String(50), default="PARSED")

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()