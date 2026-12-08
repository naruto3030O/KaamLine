-- DEMO DATA ONLY. PIN codes 999001-999004 are made up. Replace with your district's real PINs and coordinates.
INSERT INTO pincodes (pincode, village, district, state, geo) VALUES
 ('999001','Rampur','Demo District','Demo State', ST_MakePoint(80.0000,26.0000)::geography),
 ('999002','Sitapur Khurd','Demo District','Demo State', ST_MakePoint(80.0500,26.0200)::geography),
 ('999003','Bazaar Town','Demo District','Demo State', ST_MakePoint(80.1500,26.0500)::geography),
 ('999004','Far Village','Demo District','Demo State', ST_MakePoint(80.8000,26.4000)::geography);
