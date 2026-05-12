"""Data models for resume parsing and job search."""

from typing import Optional
from pydantic import BaseModel


class BasicInfo(BaseModel):
    name: str = ""
    role: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""
    age: Optional[int] = None
    experience: str = ""
    target: str = ""


class Expectation(BaseModel):
    city: list[str] = []
    salary: str = ""
    direction: list[str] = []


class Education(BaseModel):
    school: str
    major: str
    degree: str
    time: str
    highlight: str = ""


class WorkExperience(BaseModel):
    company: str
    role: str
    time: str
    points: list[str] = []


class Project(BaseModel):
    name: str
    role: str
    time: str
    desc: str
    tags: list[str] = []


class Skills(BaseModel):
    core: list[str] = []
    llm: list[str] = []
    infra: list[str] = []
    soft: list[str] = []


class ResumeJSON(BaseModel):
    basic: BasicInfo = BasicInfo()
    expect: Expectation = Expectation()
    education: list[Education] = []
    work: list[WorkExperience] = []
    projects: list[Project] = []
    skills: Skills = Skills()


class JobItem(BaseModel):
    id: str
    title: str
    company: str
    city: str
    salary: str
    skills: list[str] = []
    score: int = 0
    reason: str = ""
    url: str
