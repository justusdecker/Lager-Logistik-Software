from src.build_flask import app, GET, render_template
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from main import LagerSystem

@app.route('/',methods = [GET])
def index():
    """
    Index redirects to /Jobs
    """
    lager = LagerSystem("lager.db")
    
    return render_template('main.html',
                           show_item_amount = lager.get_collection_amount(),
                           storage_location_amount = lager.get_storage_location_amount(),
                           bookings_today = 69,
                           minimum_stock_level_amount =lager.get_minimum_stock_level_amount(),
                           activitys = lager.get_history(),
                           minimum_stock_levels = lager.get_minimum_stock_levels()
                           )
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lager.sqlite"
app.run(host='0.0.0.0',port=5000,debug=True)