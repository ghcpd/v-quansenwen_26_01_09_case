"""
Example handlers for demonstration and testing.
"""

import time
import random


def send_email(payload):
    """
    Send an email notification.
    
    Expected payload:
        - to: Email recipient
        - subject: Email subject
        - body: Email body
        
    Note: This is a mock implementation.
    """
    print(f"Sending email to {payload.get('to')}")
    
    # Simulate some work
    time.sleep(0.5)
    
    # Occasionally fail to demonstrate retry
    if random.random() < 0.1:
        raise ConnectionError("SMTP server unavailable")
    
    return {"status": "sent"}


def process_order(payload):
    """
    Process an order.
    
    Expected payload:
        - order_id: Order identifier
        - items: List of items (optional)
        
    Returns order processing result.
    """
    order_id = payload.get("order_id")
    
    if not order_id:
        raise ValueError("order_id is required")
    
    # Simulate processing
    time.sleep(1)
    
    return {
        "order_id": order_id,
        "status": "processed",
        "timestamp": time.time(),
    }


def generate_report(payload):
    """
    Generate a report.
    
    This is a long-running task that may exceed default timeout.
    Consider adjusting task timeout for this handler.
    
    Expected payload:
        - report_type: Type of report
        - date_range: Date range for report data
    """
    report_type = payload.get("report_type", "summary")
    
    # Reports can take a while
    time.sleep(5)
    
    return {
        "report_type": report_type,
        "generated_at": time.time(),
        "data": "...",  # Would contain actual report data
    }


def cleanup_expired(payload):
    """
    Clean up expired records.
    
    This is typically run as a scheduled task.
    
    Expected payload:
        - max_age: Maximum age in seconds (optional, defaults to 24 hours)
        - dry_run: If True, don't actually delete (optional)
    """
    max_age = payload.get("max_age", 86400)
    dry_run = payload.get("dry_run", False)
    
    # Simulate cleanup
    deleted_count = random.randint(0, 100)
    
    if dry_run:
        return {"would_delete": deleted_count}
    
    return {"deleted": deleted_count}


def sync_external_data(payload):
    """
    Sync data from external API.
    
    This task may fail due to rate limiting or API availability.
    Recommended to use with ConditionalRetry policy.
    
    Expected payload:
        - source: External data source identifier
        - since: Timestamp to sync from (optional)
    """
    source = payload.get("source")
    
    if not source:
        raise ValueError("source is required")
    
    # Simulate API call
    time.sleep(2)
    
    # Simulate occasional rate limiting
    if random.random() < 0.2:
        raise ConnectionError("Rate limited by external API")
    
    return {
        "source": source,
        "records_synced": random.randint(10, 500),
    }
