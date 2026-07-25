# BAIOS Architecture

---

Layer 1

Kernel
(هسته مرکزی)

وظیفه:

هماهنگ‌سازی کل سیستم

---

Layer 2

Shared

کلاس‌های مشترک

مانند:

BaseEntity

Result

ValueObject

Event

---

Layer 3

Domains

هر کسب‌وکار مستقل

مانند

Contract

Citizen

Business

Meeting

Workflow

Insurance

---

Layer 4

Application

هماهنگی بین Domainها

---

Layer 5

Infrastructure

Database

API

Message Broker

Storage

Authentication

---

Layer 6

AI Layer

AI Agents

LLM

RAG

Recommendation Engine

Prediction Engine

---

Layer 7

Presentation

Dashboard

Web

Mobile

ChatBot

Voice
Entity

↓

Domain Event

↓

Event Bus

↓

Event Dispatcher

↓

AI Coordinator

↓

Domain Agents

↓

Infrastructure