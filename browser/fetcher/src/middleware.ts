export abstract class AbstractBaseMiddleware {
/**
 * Middleware must not consume the body of the given Request/Response.
 * Middleware must not change request/response url.
 * Use clone() if necessary.
 */

  // ------------------------------------------
  // Helper Methods
  // ------------------------------------------

  getCookie(name: string): string | null {
    const prefix = `${name}=`;

    for (const cookie of document.cookie.split(';')) {
      const trimmedCookie = cookie.trim();

      if (trimmedCookie.startsWith(prefix)) {
        return trimmedCookie.slice(prefix.length);
      }
    }

    return null;
  }

  // ------------------------------------------
  // Adaptor Properties / Methods
  // ------------------------------------------

  async processRequest(request: Request): Promise<Request> {
    return request
  }

  async processResponse(response: Response, request: Request): Promise<[Response, Request]> {
    return [response, request]
  }
}
