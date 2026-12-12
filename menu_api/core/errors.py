"""Stable public errors; upstream exception details stay in server logs."""


class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 500):
        super().__init__(message)
        self.code = f"restaurantMenuSummarizer/{code}"
        self.message = message
        self.status = status

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "details": {}}}
