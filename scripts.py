import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "price_automation.settings")
django.setup()

import logging
import json
from post_office.models import EmailTemplate

def upload_templates(directory):
    for filename in os.listdir(directory):
        if filename.endswith(".html"):
            file_path = os.path.join(directory, filename)
            with open(file_path, "r") as f:
                content = f.read()
                template_name = os.path.splitext(filename)[0]
                # Save or update the template in the database
                email_template, created = EmailTemplate.objects.update_or_create(
                    name=template_name,
                    defaults={"subject": template_name, "html_content": content},
                )
                if created:
                    print(f"Template '{template_name}' created successfully.")
                else:
                    print(f"Template '{template_name}' updated successfully.")


upload_templates("templates")



from apps.shipping.models import Shipping,ShippingItems


all_shipping_items = ShippingItems.objects.all()

# Add this diagnostic to your code temporarily:
for item in all_shipping_items:
    print(f"Product: {item.product.name}")
    print(f"  Value: ${item.unit_price}")
    print(f"  Calculated price: ${unit_cost + (total_cost * (unit_cost/total_value))}")
    print(f"  Market price (if known): ${item.product.market_price}")
    print(f"  Shipping weight: {item.product.weight}kg")
    # If calculated_price > market_price * 1.3, you have a problem