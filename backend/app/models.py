from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    videos = relationship("Video", back_populates="user", cascade="all, delete-orphan")


class Video(Base):
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    youtube_url = Column(String, nullable=False)
    title = Column(String, nullable=True)
    is_pinned = Column(Integer, default=0) # SQLite boolean
    transcript = Column(Text, nullable=True)
    status = Column(String, default="completed")  # pending, processing, completed, failed
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="videos")
    summary = relationship("Summary", back_populates="video", uselist=False, cascade="all, delete-orphan")
    quizzes = relationship("Quiz", back_populates="video", cascade="all, delete-orphan")
    downloads = relationship("Download", back_populates="video", cascade="all, delete-orphan")


class Summary(Base):
    __tablename__ = "summaries"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False, unique=True)
    bullet_summary = Column(Text, nullable=False)  # JSON serialized
    short_summary = Column(Text, nullable=False)
    key_points = Column(Text, nullable=False)      # JSON serialized
    notes = Column(Text, nullable=False)           # JSON serialized

    video = relationship("Video", back_populates="summary")


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    questions = Column(Text, nullable=False)  # JSON serialized array of MCQs
    answers = Column(Text, nullable=False)    # JSON serialized array of answers
    status = Column(String, default="completed")  # pending, processing, completed, failed

    video = relationship("Video", back_populates="quizzes")


class Download(Base):
    __tablename__ = "downloads"

    id = Column(Integer, primary_key=True, index=True)
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=False)
    file_type = Column(String, nullable=False)  # "summary", "notes", "quiz"
    file_path = Column(String, nullable=False)

    video = relationship("Video", back_populates="downloads")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(String, primary_key=True, index=True) # UUID from celery
    video_id = Column(Integer, ForeignKey("videos.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    job_type = Column(String, nullable=False)  # "process_video", "regenerate_quiz"
    status = Column(String, nullable=False, default="pending") # pending, processing, completed, failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
