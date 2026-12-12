"""Request-scoped access to the application service."""

from fastapi import Request

from menu_api.services.menu import MenuService


def get_service(request: Request) -> MenuService:
    return request.app.state.menu_service
