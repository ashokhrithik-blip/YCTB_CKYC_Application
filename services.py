import os
import zipfile
import pandas as pd
from datetime import datetime
from sqlalchemy.orm import Session
from models import BatchHistory, CustomerRecord

# Institutional Credentials
FI_CODE = "IN4464"
REGION_CODE = "518360/1000"
IA_CODE = "IA028807"
DEFAULT_PINCODE = "518360"
DEFAULT_STATE = "AP"
DEFAULT_COUNTRY = "IN"

def split_name(full_name: str):
    if not isinstance(full_name, str) or not full_name.strip():
        return "", "", ""
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0], "", ""
    elif len(parts) == 2:
        return parts[0], "", parts[1]
    else:
        return parts[0], " ".join(parts[1:-1]), parts[-1]

def split_address(address: str, max_len=55):
    if not isinstance(address, str) or not address.strip():
        return "", "", ""
    words = address.split()
    lines = ["", "", ""]
    curr_line = 0
    for word in words:
        if len(lines[curr_line]) + len(word) + 1 <= max_len:
            lines[curr_line] = (lines[curr_line] + " " + word).strip()
        else:
            curr_line += 1
            if curr_line > 2:
                break
            lines[curr_line] = word
    return lines[0], lines[1], lines[2]

def get_next_batch_sequence(db: Session) -> int:
    last_batch = db.query(BatchHistory).order_by(BatchHistory.batch_seq_num.desc()).first()
    if last_batch:
        return last_batch.batch_seq_num + 1
    return 1

def process_customer_excel_and_generate_ckyc(file_path: str, db: Session):
    df = pd.read_excel(file_path)
    
    # Filter Individuals
    ind_df = df[df['CustType'].astype(str).str.upper().str.startswith('IND', na=True)].copy()
    
    batch_seq = get_next_batch_sequence(db)
    today_str = datetime.today().strftime('%d-%m-%Y')
    today_file_date = datetime.today().strftime('%d%m%Y')
    
    txt_filename = f"{FI_CODE}_{DEFAULT_PINCODE}_{today_file_date}_V1.3_{IA_CODE}_U{batch_seq:05d}.txt"
    zip_filename = f"{FI_CODE}_REGION13_{today_file_date}_V1.3_{IA_CODE}_U{batch_seq:05d}.zip"
    
    output_dir = "generated_batches"
    os.makedirs(output_dir, exist_ok=True)
    
    txt_filepath = os.path.join(output_dir, txt_filename)
    zip_filepath = os.path.join(output_dir, zip_filename)
    
    rows = []
    
    # Header Record (Record Type 10)
    header = f"10|{FI_CODE}|{REGION_CODE}|{len(ind_df)}|V1.3|{today_str}|{IA_CODE}|U{batch_seq:05d}||||"
    rows.append(header)
    
    # Detail Records (Record Type 20)
    for idx, row in ind_df.iterrows():
        fname, mname, lname = split_name(str(row.get('NAME', '')))
        addr1, addr2, addr3 = split_address(str(row.get('Address', '')))
        
        pincode = str(row.get('PNCODE', '')).split('.')[0]
        if not pincode or pincode == 'nan':
            pincode = DEFAULT_PINCODE
            
        gender = str(row.get('Gender', 'M')).strip().upper()
        gender_code = 'M' if gender.startswith('M') else ('F' if gender.startswith('F') else 'T')
        
        dob = pd.to_datetime(row.get('DOB'), errors='coerce')
        dob_str = dob.strftime('%d-%m-%Y') if pd.notnull(dob) else ""
        
        pan = str(row.get('PAN', '')).strip()
        pan = pan if len(pan) == 10 else ""
        
        cust_id = str(row.get('CustID', f"CUST{idx+1}"))
        mobile = str(row.get('Mobile', '')).split('.')[0]
        email = str(row.get('EMAILID', ''))
        father = str(row.get('Father', ''))
        
        # Build Detail Pipe-delimited string
        detail_fields = [
            "20",                       # Record Type
            cust_id,                    # CustID
            "01",                       # Application Type
            "01",                       # Account Type
            "",                         # Constitution Type
            gender_code,                # Gender
            fname, mname, lname,        # First, Middle, Last Name
            father,                     # Father Name
            "",                         # Mother Name
            dob_str,                    # DOB
            pan,                        # PAN
            "",                         # Form60
            addr1, addr2, addr3,        # Address Lines
            str(row.get('City', '')),   # City
            pincode,                    # Pincode
            DEFAULT_STATE,              # State Code
            DEFAULT_COUNTRY,            # Country Code
            mobile,                     # Mobile
            email                       # Email
        ]
        
        rows.append("|".join(detail_fields))
        
        # Save parsed record to Database
        db_cust = CustomerRecord(
            batch_seq_num=batch_seq,
            cust_id=cust_id,
            full_name=str(row.get('NAME', '')),
            first_name=fname,
            middle_name=mname,
            last_name=lname,
            gender=gender_code,
            dob=dob_str,
            pan=pan,
            address_line1=addr1,
            address_line2=addr2,
            address_line3=addr3,
            pincode=pincode,
            state=DEFAULT_STATE,
            mobile=mobile,
            email=email
        )
        db.add(db_cust)

    # Write CKYC Text File
    with open(txt_filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(rows))
        
    # Compress into CKYC standard ZIP package
    with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipf.write(txt_filepath, arcname=txt_filename)
        
    # Clean up standalone txt file
    if os.path.exists(txt_filepath):
        os.remove(txt_filepath)
        
    # Record Batch in Database
    db_batch = BatchHistory(
        batch_seq_num=batch_seq,
        file_name=zip_filename,
        record_count=len(ind_df),
        status="GENERATED"
    )
    db.add(db_batch)
    db.commit()
    
    return zip_filename, len(ind_df), batch_seq