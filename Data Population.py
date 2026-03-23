import mysql.connector
from faker import Faker
import random
from datetime import datetime, timedelta
import json
from werkzeug.security import generate_password_hash

# Initialize Faker
fake = Faker()
Faker.seed(12345)  # For reproducibility


# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Netone2004#*",
        database="real_estate_db"
    )


# Generate Users (for authentication)
def generate_users(cursor, num_users=30):
    roles = ['admin', 'manager', 'agent', 'client', 'client', 'client']  # Weighted towards clients

    # Create admin user
    admin_password = generate_password_hash('admin123')
    cursor.execute("""
        INSERT INTO users (username, email, password_hash, role, is_active) 
        VALUES (%s, %s, %s, %s, %s)
    """, ('admin', 'admin@rems.com', admin_password, 'admin', True))

    # Create manager users
    for i in range(2):
        username = f"manager{i + 1}"
        email = f"manager{i + 1}@rems.com"
        password = generate_password_hash('manager123')
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, role, is_active) 
            VALUES (%s, %s, %s, %s, %s)
        """, (username, email, password, 'manager', True))

    # Create regular users
    for i in range(num_users - 3):  # Subtract admin and 2 managers
        username = fake.user_name()
        email = fake.email()
        password = generate_password_hash('password123')
        role = random.choice(roles)

        # Ensure username is unique
        while True:
            try:
                cursor.execute("""
                    INSERT INTO users (username, email, password_hash, role, is_active) 
                    VALUES (%s, %s, %s, %s, %s)
                """, (username, email, password, role, True))
                break
            except:
                username = fake.user_name() + str(random.randint(1, 999))

    print(f"Generated users")


# Generate Agents
def generate_agents(cursor, num_agents=15):
    specializations = ['Residential', 'Commercial', 'Luxury', 'First-time Buyers', 'Investors', 'Property Management']
    statuses = ['Active', 'Active', 'Active', 'Inactive', 'On Leave']  # Weighted

    for i in range(num_agents):
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name.lower()}.{last_name.lower()}@{fake.free_email_domain()}"
        phone = fake.phone_number()[:30]  # Truncate to fit VARCHAR(30)
        hire_date = fake.date_between(start_date='-5y', end_date='today')
        commission_rate = round(random.uniform(0.02, 0.06), 2)
        status = random.choice(statuses)
        specialization = random.choice(specializations)

        cursor.execute("""
            INSERT INTO Agents (first_name, last_name, email, phone, hire_date, 
                              commission_rate, status, specialization)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (first_name, last_name, email, phone, hire_date,
              commission_rate, status, specialization))

    print(f"Generated {num_agents} agents")


# Generate Clients
def generate_clients(cursor, num_clients=50):
    client_types = ['Buyer', 'Seller', 'Renter', 'Landlord']

    for _ in range(num_clients):
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name.lower()}.{last_name.lower()}@{fake.free_email_domain()}"
        phone = fake.phone_number()[:30]
        client_type = random.choice(client_types)

        # Set budget based on client type
        if client_type in ['Buyer', 'Seller']:
            budget_min = random.randint(100000, 300000)
            budget_max = budget_min + random.randint(50000, 200000)
        elif client_type == 'Renter':
            budget_min = random.randint(800, 2000)
            budget_max = budget_min + random.randint(200, 800)
        else:  # Landlord
            budget_min = random.randint(200000, 500000)
            budget_max = budget_min + random.randint(100000, 300000)

        # Generate preferences as JSON
        preferences = {
            'bedrooms': random.randint(1, 5),
            'bathrooms': random.randint(1, 4),
            'property_type': random.choice(['Single Family', 'Condo', 'Townhouse']),
            'parking': random.choice([True, False]),
            'pets_allowed': random.choice([True, False])
        }

        # Generate preferred locations (2-3 cities)
        cities = [fake.city() for _ in range(random.randint(2, 3))]
        preferred_locations = ', '.join(cities)

        cursor.execute("""
            INSERT INTO Clients (first_name, last_name, email, phone, client_type,
                               budget_min, budget_max, preferred_locations, preferences)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (first_name, last_name, email, phone, client_type,
              budget_min, budget_max, preferred_locations, json.dumps(preferences)))

    print(f"Generated {num_clients} clients")


# Generate Properties
def generate_properties(cursor, num_properties=40):
    property_types = ['Single Family', 'Condo', 'Townhouse', 'Multi-Family', 'Commercial']
    statuses = ['Available', 'Available', 'Pending', 'Sold', 'Rented', 'Off Market']
    cities = ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix', 'Philadelphia',
              'San Antonio', 'San Diego', 'Dallas', 'San Jose', 'Austin', 'Jacksonville',
              'Fort Worth', 'Columbus', 'Charlotte', 'San Francisco', 'Indianapolis', 'Seattle',
              'Denver', 'Washington', 'Boston', 'Nashville', 'Baltimore', 'Oklahoma City']
    states = ['NY', 'CA', 'IL', 'TX', 'AZ', 'PA', 'TX', 'CA', 'TX', 'CA', 'TX', 'FL',
              'TX', 'OH', 'NC', 'CA', 'IN', 'WA', 'CO', 'DC', 'MA', 'TN', 'MD', 'OK']

    for _ in range(num_properties):
        address = fake.street_address()
        city_index = random.randint(0, len(cities) - 1)
        city = cities[city_index]
        state = states[city_index]
        zip_code = fake.zipcode()
        property_type = random.choice(property_types)

        # Set property details based on type
        if property_type == 'Commercial':
            bedrooms = None
            bathrooms = None
            square_metres = random.randint(200, 1000)  # 200-1000 m²
            lot_size = round(random.uniform(0.05, 0.5), 2)  # 0.05-0.5 hectares
        else:
            bedrooms = random.randint(1, 6)
            bathrooms = random.randint(1, 4)
            square_metres = random.randint(60, 350)  # 60-350 m²
            lot_size = round(random.uniform(0.01, 0.2), 2)  # 0.01-0.2 hectares

        year_built = random.randint(1950, 2023)
        parking_spaces = random.randint(0, 4)
        description = fake.text(max_nb_chars=200)

        # Features as JSON
        features = {
            'central_air': random.choice([True, False]),
            'fireplace': random.choice([True, False]),
            'pool': random.choice([True, False]),
            'basement': random.choice([True, False]),
            'garage': random.randint(0, 3),
            'hardwood_floors': random.choice([True, False]),
            'stainless_steel_appliances': random.choice([True, False]),
            'walk_in_closets': random.choice([True, False])
        }

        status = random.choice(statuses)

        cursor.execute("""
            INSERT INTO Properties (address, city, state, zip_code, property_type,
                                  bedrooms, bathrooms, square_metres, lot_size, year_built,
                                  parking_spaces, description, features, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (address, city, state, zip_code, property_type,
              bedrooms, bathrooms, square_metres, lot_size, year_built,
              parking_spaces, description, json.dumps(features), status))

    print(f"Generated {num_properties} properties")


# Generate Listings
def generate_listings(cursor, num_listings=60):
    # Get all property IDs
    cursor.execute("SELECT property_id, property_type, square_metres FROM Properties")
    properties = cursor.fetchall()

    # Get all agent IDs (active agents only)
    cursor.execute("SELECT agent_id, commission_rate FROM Agents WHERE status = 'Active'")
    agents = cursor.fetchall()

    if not properties or not agents:
        print("No properties or agents found")
        return

    listing_types = ['Sale', 'Rent']
    statuses = ['Active', 'Active', 'Expired', 'Withdrawn', 'Sold', 'Rented']

    listings_created = 0
    for _ in range(min(num_listings, len(properties) * 2)):
        property_id, prop_type, sqm = random.choice(properties)
        agent_id, commission_rate = random.choice(agents)

        # Check if property already has an active listing
        cursor.execute("""
            SELECT COUNT(*) FROM Listings 
            WHERE property_id = %s AND status IN ('Active', 'Pending')
        """, (property_id,))
        if cursor.fetchone()[0] > 0 and random.random() < 0.7:
            continue  # Skip if property already has active listing (70% of the time)

        listing_date = fake.date_between(start_date='-2y', end_date='today')

        # Generate price based on property type and size
        if prop_type == 'Commercial':
            base_price_per_sqm = random.randint(3000, 8000)
        else:
            base_price_per_sqm = random.randint(2000, 6000)

        list_price = sqm * base_price_per_sqm

        listing_type = random.choice(listing_types)
        if listing_type == 'Rent':
            list_price = list_price // 120  # Approximate monthly rent (price/10 years)

        status = random.choice(statuses)

        # If listing is old, more likely to be Sold/Rented
        days_old = (datetime.now().date() - listing_date).days
        if days_old > 180 and status in ['Active', 'Expired']:
            status = random.choice(['Sold', 'Rented', 'Expired'])

        marketing_description = fake.text(max_nb_chars=300)

        cursor.execute("""
            INSERT INTO Listings (property_id, agent_id, listing_date, list_price,
                                listing_type, status, commission_percentage, marketing_description)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (property_id, agent_id, listing_date, list_price,
              listing_type, status, commission_rate, marketing_description))
        listings_created += 1

    print(f"Generated {listings_created} listings")


# Generate Appointments
def generate_appointments(cursor, num_appointments=100):
    # Get active listings
    cursor.execute("SELECT listing_id FROM Listings WHERE status IN ('Active', 'Pending')")
    listing_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT client_id FROM Clients")
    client_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT agent_id FROM Agents WHERE status = 'Active'")
    agent_ids = [row[0] for row in cursor.fetchall()]

    if not listing_ids or not client_ids or not agent_ids:
        print("Missing required data for appointments")
        return

    appt_types = ['Showing', 'Open House', 'Consultation', 'Inspection']
    statuses = ['Scheduled', 'Completed', 'Cancelled', 'No Show']

    for _ in range(num_appointments):
        listing_id = random.choice(listing_ids)
        client_id = random.choice(client_ids)
        agent_id = random.choice(agent_ids)

        appt_date = fake.date_between(start_date='-3m', end_date='+1m')

        # Generate random time between 9 AM and 5 PM
        hour = random.randint(9, 17)
        minute = random.choice([0, 15, 30, 45])
        appt_time = f"{hour:02d}:{minute:02d}:00"

        appt_type = random.choice(appt_types)

        # Determine status based on date
        if appt_date < datetime.now().date():
            # Past appointments more likely to be completed
            status = random.choices(['Completed', 'Cancelled', 'No Show'],
                                    weights=[0.7, 0.2, 0.1])[0]
        elif appt_date == datetime.now().date():
            status = random.choices(['Scheduled', 'Completed', 'Cancelled'],
                                    weights=[0.6, 0.3, 0.1])[0]
        else:
            status = 'Scheduled'

        notes = fake.sentence() if random.random() > 0.7 else None

        cursor.execute("""
            INSERT INTO Appointments (listing_id, client_id, agent_id, appointment_date,
                                    appointment_time, appointment_type, status, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (listing_id, client_id, agent_id, appt_date, appt_time,
              appt_type, status, notes))

    print(f"Generated {num_appointments} appointments")


# Generate Transactions
def generate_transactions(cursor, num_transactions=40):
    from decimal import Decimal

    # Get completed listings (Sold or Rented)
    cursor.execute("""
        SELECT l.listing_id, l.property_id, l.agent_id, l.list_price, 
               l.listing_type, l.commission_percentage, l.listing_date
        FROM Listings l
        WHERE l.status IN ('Sold', 'Rented')
    """)
    completed_listings = cursor.fetchall()

    cursor.execute("SELECT client_id FROM Clients WHERE client_type IN ('Buyer', 'Renter')")
    client_ids = [row[0] for row in cursor.fetchall()]

    if not completed_listings or not client_ids:
        print("No completed listings or clients found")
        return

    transaction_count = min(num_transactions, len(completed_listings))
    selected_listings = random.sample(completed_listings, transaction_count)

    for listing in selected_listings:
        listing_id, property_id, agent_id, list_price, listing_type, commission_rate, listing_date = listing

        # FIX 1: Convert Decimal to float for calculation
        list_price_float = float(list_price)

        # Sale price might be slightly different from list price
        price_factor = random.uniform(0.95, 1.08)
        sale_price = round(list_price_float * price_factor, 2)

        # Transaction date should be after listing date
        min_date = max(listing_date, datetime.now().date() - timedelta(days=365))
        max_date = min(datetime.now().date(), listing_date + timedelta(days=180))

        if min_date > max_date:
            transaction_date = datetime.now().date()
        else:
            transaction_date = fake.date_between(start_date=min_date, end_date=max_date)

        client_id = random.choice(client_ids)

        if listing_type == 'Sale':
            transaction_type = 'Sale'
            closing_date = transaction_date + timedelta(days=random.randint(30, 60))
        else:
            transaction_type = 'Rental'
            closing_date = transaction_date

        status = 'Completed'
        payment_method = random.choice(['Cash', 'Mortgage', 'Wire Transfer', 'Check', 'Bank Transfer'])

        cursor.execute("""
            INSERT INTO Transactions (listing_id, client_id, agent_id, transaction_date,
                                    sale_price, commission_percentage, transaction_type,
                                    closing_date, payment_method, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (listing_id, client_id, agent_id, transaction_date,
              sale_price, float(commission_rate), transaction_type,  # FIX 2: Convert commission_rate to float
              closing_date, payment_method, status))

        # Also create a contract for the transaction
        contract_date = transaction_date
        start_date = transaction_date
        end_date = start_date + timedelta(days=random.randint(365, 1825)) if transaction_type == 'Rental' else None

        contract_type = 'Purchase Agreement' if transaction_type == 'Sale' else 'Lease Agreement'

        cursor.execute("""
            INSERT INTO Contracts (transaction_id, client_id, contract_date, start_date,
                                 end_date, terms, contract_type, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (cursor.lastrowid, client_id, contract_date, start_date,
              end_date, fake.text(max_nb_chars=200), contract_type, 'Active'))

    print(f"Generated {transaction_count} transactions")


# Generate Property History
def generate_property_history(cursor, num_history_entries=80):
    cursor.execute("SELECT property_id FROM Properties")
    property_ids = [row[0] for row in cursor.fetchall()]

    cursor.execute("SELECT agent_id FROM Agents")
    agent_ids = [row[0] for row in cursor.fetchall()]

    if not property_ids or not agent_ids:
        return

    fields = ['status', 'list_price', 'description', 'features', 'bedrooms', 'bathrooms']

    for _ in range(num_history_entries):
        property_id = random.choice(property_ids)
        field_changed = random.choice(fields)

        if field_changed == 'status':
            old_value = random.choice(['Available', 'Pending', 'Active'])
            new_value = random.choice(['Pending', 'Sold', 'Rented', 'Available'])
        elif field_changed == 'list_price':
            old_value = str(random.randint(200000, 500000))
            new_value = str(random.randint(200000, 500000))
        elif field_changed == 'bedrooms':
            old_value = str(random.randint(1, 5))
            new_value = str(random.randint(1, 5))
        else:
            old_value = fake.sentence()[:50]
            new_value = fake.sentence()[:50]

        change_date = fake.date_time_between(start_date='-1y', end_date='now')
        changed_by = random.choice(agent_ids) if random.random() > 0.3 else None

        cursor.execute("""
            INSERT INTO Property_History (property_id, change_date, field_changed,
                                       old_value, new_value, changed_by)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (property_id, change_date, field_changed, old_value, new_value, changed_by))

    print(f"Generated {num_history_entries} property history entries")


# Main execution
def main():
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        print("Starting data population...")

        # Generate data in order (respecting foreign keys)
        generate_users(cursor)
        conn.commit()
        print(" Users table populated")

        generate_agents(cursor)
        conn.commit()
        print(" Agents table populated")

        generate_clients(cursor)
        conn.commit()
        print(" Clients table populated")

        generate_properties(cursor)
        conn.commit()
        print(" Properties table populated")

        generate_listings(cursor)
        conn.commit()
        print(" Listings table populated")

        generate_appointments(cursor)
        conn.commit()
        print(" Appointments table populated")

        generate_transactions(cursor)
        conn.commit()
        print(" Transactions table populated")

        generate_property_history(cursor)
        conn.commit()
        print(" Property_History table populated")

        print("\n" + "=" * 50)
        print(" DATA POPULATION COMPLETED SUCCESSFULLY!")
        print("=" * 50)

        # Show summary
        cursor.execute("SELECT COUNT(*) FROM users")
        users_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Agents")
        agents_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Clients")
        clients_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Properties")
        properties_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Listings")
        listings_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Appointments")
        appointments_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM Transactions")
        transactions_count = cursor.fetchone()[0]

        print(f"\nDatabase Summary:")
        print(f"  Users: {users_count}")
        print(f"  Agents: {agents_count}")
        print(f"  Clients: {clients_count}")
        print(f"  Properties: {properties_count}")
        print(f"  Listings: {listings_count}")
        print(f"  Appointments: {appointments_count}")
        print(f"  Transactions: {transactions_count}")

    except Exception as e:
        print(f"\n ERROR: {e}")
        conn.rollback()
        import traceback
        traceback.print_exc()
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()