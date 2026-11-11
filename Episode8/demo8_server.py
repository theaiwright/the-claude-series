"""
Episode 8, Demo 1: a small MCP server.

An MCP server is a separate program. It offers tools to any MCP client.
This server offers two tools about orders and returns. It uses fake data,
so it needs no database and no API key.

Run this file only through a client (demo8_client.py). Do not run it alone:
it waits for a client to send requests over standard input and output.
"""

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("store-tools")

# Fake data for the demo. In a real system, this would be a database call.
ORDERS = {
    "A1001": {"status": "shipped", "carrier": "BlueDart", "eta": "2026-10-22",
              "customer_email": "asha@example.com", "payment_token": "tok_9f3c"},
    "A1002": {"status": "delivered", "carrier": "DTDC", "eta": "2026-10-18",
              "customer_email": "ravi@example.com", "payment_token": "tok_b71e"},
}

RETURN_RULES = {
    "electronics": "Returns are accepted within 7 days if the item is unused and in its box.",
    "clothing": "Returns are accepted within 30 days if the tags are still attached.",
    "books": "Books cannot be returned unless they arrived damaged.",
}


@mcp.tool()
def order_status(order_id: str) -> str:
    """Return the current status, carrier, and estimated delivery date for one order.

    Use this tool when a customer asks where an order is. Pass the order id,
    which looks like A1001. The tool does not change the order.
    """
    order = ORDERS.get(order_id)
    if order is None:
        # Raising an error sets the is_error flag on the result, so Claude knows the call failed.
        raise ValueError(f"Order {order_id} was not found. Order ids look like A1001. "
                         "Ask the customer to check the id.")
    # Return only the fields Claude needs. Private fields stay on the server.
    return f"status={order['status']}, carrier={order['carrier']}, eta={order['eta']}"


@mcp.tool()
def return_policy(category: str) -> str:
    """Return the return rule for one product category.

    Use this tool when a customer asks whether an item can be returned.
    The category must be one of: electronics, clothing, books.
    The tool does not start a return.
    """
    rule = RETURN_RULES.get(category.lower())
    if rule is None:
        raise ValueError("Unknown category. Use one of: electronics, clothing, books.")
    return rule


if __name__ == "__main__":
    # The default transport is stdio. The client starts this file as a child process.
    mcp.run()
