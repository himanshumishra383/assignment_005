from fastapi import Request
from app.services.vector_store import VectorStoreService
from app.services.llm_service import LLMService


def get_vector_store(request: Request) -> VectorStoreService:
    return request.app.state.vector_store


def get_llm_service(request: Request) -> LLMService:
    return request.app.state.llm_service
