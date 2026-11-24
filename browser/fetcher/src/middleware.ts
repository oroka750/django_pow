export abstract class AbstractBaseMiddleware {
/**
 * Middleware must not consume the body of the given Request/Response.
 * Middleware must not change request url.
 * Use clone() if necessary.
 */

  // ------------------------------------------
  // Adaptor Properties / Methods
  // ------------------------------------------

  protected async processRequest(request: Request): Promise<Request> {
    return request
  }

  protected async processResponse(response: Response, request: Request): Promise<[Response, Request]> {
    return [response, request]
  }

  // ------------------------------------------
  // Public Methods
  // ------------------------------------------

  protected getCookie(name: string): string | null {
    const prefix = `${name}=`;

    for (const cookie of document.cookie.split(';')) {
      const trimmedCookie = cookie.trim();

      if (trimmedCookie.startsWith(prefix)) {
        return trimmedCookie.slice(prefix.length);
      }
    }

    return null;
  }

  async _processRequest(request: Request): Promise<Request> {
    return this.processRequest(request)
  }

  async _processResponse(response: Response, request: Request): Promise<[Response, Request]> {
    return this.processResponse(response, request)
  }
}
