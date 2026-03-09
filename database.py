import sqlite3
from typing import List, Optional

from models import Product, ProductCreate
from errors import Missing, Duplicate

DB_PATH = "pennywise.db"

conn = sqlite3.connect(DB_PATH, check_same_thread=False)
conn.row_factory = sqlite3.Row
curs = conn.cursor()


#################################################################
# SCHEMA

curs.executescript("""
	CREATE TABLE IF NOT EXISTS product (
		id               INTEGER PRIMARY KEY AUTOINCREMENT,
		name             TEXT    NOT NULL,
		category         TEXT    NOT NULL,
		store            TEXT    NOT NULL,
		location         TEXT    NOT NULL,
		price            REAL    NOT NULL,
		unit             TEXT    NOT NULL DEFAULT 'each',
		typical_quantity REAL    NOT NULL DEFAULT 1.0,
		priority         INTEGER NOT NULL DEFAULT 4,
		frequency_score  REAL    NOT NULL DEFAULT 0.0
	);

	CREATE TABLE IF NOT EXISTS category_weights (
		category          TEXT PRIMARY KEY,
		is_staple         BOOLEAN DEFAULT FALSE,
		importance_weight REAL    DEFAULT 1.0
	);

	CREATE INDEX IF NOT EXISTS idx_location ON product(location);
	CREATE INDEX IF NOT EXISTS idx_store    ON product(store);
	CREATE INDEX IF NOT EXISTS idx_category ON product(category);
""")
conn.commit()


#################################################################
# ROW HELPER

def row_to_product(row) -> Product:
	return Product(**dict(row))


#################################################################
# RAW FETCHES — for analytics

def fetch_all_products() -> list:
	curs.execute("SELECT * FROM product")
	return [dict(row) for row in curs.fetchall()]

def fetch_products_by_location(location: str) -> list:
	qry = "SELECT * FROM product WHERE LOWER(location)=LOWER(:location)"
	params = {"location": location}
	curs.execute(qry, params)
	return [dict(row) for row in curs.fetchall()]


#################################################################
# PRODUCT CRUD

def get_one(id: int) -> Product:
	qry = "SELECT * FROM product WHERE id=:id"
	params = {"id": id}
	curs.execute(qry, params)
	row = curs.fetchone()
	if row:
		return row_to_product(row)
	else:
		raise Missing(msg=f"Product {id} not found")

def get_by_name_store(name: str, store: str) -> Product:
	qry = "SELECT * FROM product WHERE LOWER(name)=LOWER(:name) AND LOWER(store)=LOWER(:store)"
	params = {"name": name, "store": store}
	curs.execute(qry, params)
	row = curs.fetchone()
	if row:
		return row_to_product(row)
	else:
		raise Missing(msg=f"'{name}' not found in {store}")

def exists(name: str, store: str) -> bool:
	qry = "SELECT id FROM product WHERE LOWER(name)=LOWER(:name) AND LOWER(store)=LOWER(:store)"
	params = {"name": name, "store": store}
	curs.execute(qry, params)
	return curs.fetchone() is not None

def get_all(store: Optional[str] = None, category: Optional[str] = None, location: Optional[str] = None) -> List[Product]:
	qry = "SELECT * FROM product WHERE 1=1"
	params = {}
	if store:
		qry += " AND LOWER(store)=LOWER(:store)"
		params["store"] = store
	if category:
		qry += " AND LOWER(category)=LOWER(:category)"
		params["category"] = category
	if location:
		qry += " AND LOWER(location)=LOWER(:location)"
		params["location"] = location
	qry += " ORDER BY category, priority, name"
	curs.execute(qry, params)
	return [row_to_product(row) for row in curs.fetchall()]

def get_by_location(location: str) -> List[Product]:
	qry = "SELECT * FROM product WHERE LOWER(location)=LOWER(:location) ORDER BY category, priority, name"
	params = {"location": location}
	curs.execute(qry, params)
	return [row_to_product(row) for row in curs.fetchall()]

def get_by_category_location(category: str, location: str) -> List[Product]:
	qry = "SELECT * FROM product WHERE LOWER(category)=LOWER(:category) AND LOWER(location)=LOWER(:location) ORDER BY price"
	params = {"category": category, "location": location}
	curs.execute(qry, params)
	return [row_to_product(row) for row in curs.fetchall()]

def create(data: ProductCreate) -> Product:
	if exists(data.name, data.store):
		raise Duplicate(msg=f"'{data.name}' already exists in {data.store}")
	qry = "INSERT INTO product(name, category, store, location, price, unit, typical_quantity, priority, frequency_score) VALUES(:name, :category, :store, :location, :price, :unit, :typical_quantity, :priority, :frequency_score)"
	params = {
		"name": data.name, "category": data.category, "store": data.store,
		"location": data.location, "price": data.price, "unit": data.unit,
		"typical_quantity": data.typical_quantity, "priority": int(data.priority),
		"frequency_score": getattr(data, "frequency_score", 0.0)
	}
	curs.execute(qry, params)
	conn.commit()
	return get_one(curs.lastrowid)

def modify(id: int, data) -> Product:
	get_one(id)  #raises Missing if not found
	qry = "UPDATE product SET name=:name, category=:category, store=:store, location=:location, price=:price, unit=:unit, typical_quantity=:typical_quantity, priority=:priority, frequency_score=:frequency_score WHERE id=:id"
	params = {
		"name": data.name, "category": data.category, "store": data.store,
		"location": data.location, "price": data.price, "unit": data.unit,
		"typical_quantity": data.typical_quantity, "priority": int(data.priority),
		"frequency_score": getattr(data, "frequency_score", 0.0),
		"id": id
	}
	curs.execute(qry, params)
	conn.commit()
	return get_one(id)

def delete(id: int) -> bool:
	get_one(id)
	qry = "DELETE FROM product WHERE id=:id"
	params = {"id": id}
	curs.execute(qry, params)
	conn.commit()
	return True


#################################################################
# METADATA

def get_categories() -> List[str]:
	curs.execute("SELECT DISTINCT category FROM product ORDER BY category")
	return [row[0] for row in curs.fetchall()]

def get_stores(location: Optional[str] = None) -> List[str]:
	if location:
		qry = "SELECT DISTINCT store FROM product WHERE LOWER(location)=LOWER(:location) ORDER BY store"
		params = {"location": location}
	else:
		qry = "SELECT DISTINCT store FROM product ORDER BY store"
		params = {}
	curs.execute(qry, params)
	return [row[0] for row in curs.fetchall()]

def get_locations() -> List[str]:
	curs.execute("SELECT DISTINCT location FROM product ORDER BY location")
	return [row[0] for row in curs.fetchall()]


#################################################################
# CATEGORY WEIGHTS

def is_staple(category: str) -> bool:
	qry = "SELECT is_staple FROM category_weights WHERE LOWER(category)=LOWER(:category)"
	params = {"category": category}
	curs.execute(qry, params)
	row = curs.fetchone()
	return bool(row["is_staple"]) if row else False

def set_staple(category: str, staple: bool = True):
	qry = "INSERT INTO category_weights(category, is_staple) VALUES(:category, :staple) ON CONFLICT(category) DO UPDATE SET is_staple=excluded.is_staple"
	params = {"category": category, "staple": staple}
	curs.execute(qry, params)
	conn.commit()
