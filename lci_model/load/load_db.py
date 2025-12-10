
import bw2data as bd
from wurst import extract_brightway2_databases

def load(db):
    """
    Load and standardize an LCI database to wurst format.
    Converts brightway2 databases to wurst format or returns wurst format databases as-is.
    
    Parameters
    ----------
    db : object
        The database object to load (brightway Database name string or wurst list/dict).
    
    Returns
    -------
    list of dict
        Database in wurst format.
    
    Raises
    ------
    ValueError
        If database format is not recognized as brightway or wurst.
    """
    format_type = check_lci_format(db)
    
    if format_type == "brightway":
        # extract_brightway2_databases expects a list of database names
        if isinstance(db, str):
            return extract_brightway2_databases([db])
        else:
            return extract_brightway2_databases(db)
    elif format_type == "wurst":
        return db
    else:
        raise ValueError("Input database format not recognized as brightway or wurst.")



def check_lci_format(db):
    """
    Check whether an LCI database is brightway or wurst format.
    """
    # 1) brightway: either a bw2 Database instance or a database name string that exists
    try:
        if db in bd.databases:
            return "brightway"
    except Exception:
        # bd.databases may not be available if brightway not fully configured
        # catch unexpected attribute errors etc.
        pass

    # 2) wurst format: list of dicts with expected keys
    try:
        if isinstance(db, list) and all(isinstance(act, dict) for act in db):
            # Check for typical wurst keys
            if all("name" in act and "location" in act for act in db[:5]):
                return "wurst"
    except Exception:
        pass

    return "unknown"
