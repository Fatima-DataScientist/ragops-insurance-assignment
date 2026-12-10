import json
from pathlib import Path
D='domestic_travel.pdf'; I='international_travel.pdf'; H='home_insurance.pdf'; M='motor_insurance.pdf'; P='personal_accident.pdf'
rows=[]
def add(cat,q,a,*refs):
    rows.append(dict(id=len(rows)+1,category=cat,question=q,reference_answer=a,reference_sources=[dict(document_name=d,page_number=p) for d,p in refs],expected_abstained=not refs))
data=[
(D,1,'Maximum duration of a domestic covered trip?','Seven days.'),
(D,3,'Maximum insured age under domestic travel?','65 years.'),
(D,1,'What is a common carrier under domestic travel?','A commercial public airline.'),
(D,1,'What is a domestic travel deductible?','Amount paid out of pocket before insurance pays expenses.'),
(D,8,'Who is primary insurer for domestic checked baggage loss?','The common carrier.'),
(P,1,'What is total disablement under personal accident insurance?','Disablement entirely preventing business, occupation or usual duties.'),
(P,1,'Define accident under personal accident insurance.','Sudden unexpected unusual specific event at identifiable time and place.'),
(P,2,'When must written notice of a personal accident generally be given?','Within fourteen days of occurrence.'),
(D,14,'What documents are required for all domestic travel claims?','Original ticket or boarding pass and completed claim form.'),
(D,4,'Time limit for accidental death under domestic travel?','Within one year of accident.'),
(I,22,'What ticket is arranged for compassionate visits under international assistance?','Return economy class air ticket for family.'),
(I,22,'Age threshold for dependent children under international return assistance?','Below 18 years.'),
(H,3,'What does the home aircraft damage endorsement cover?','Direct insured property damage from aircraft, aerial devices or dropped articles, subject to premium and conditions.'),
(H,1,'What happens if a home premium installment is late?','Cover is suspended.'),
(M,3,'What if a motor insurance certificate is lost?','Immediately notify company.')]
for d,p,q,a in data:add('simple factual',q,a,(d,p))
data=[
(D,7,'Is a two-hour weather-related domestic flight delay eligible and what evidence is needed?','Reasonable additional expenses subject to schedule limit, with supporting receipts.'),
(D,8,'Can domestic baggage loss be paid if the carrier denies a late claim?','No, insurer is secondary to carrier.'),
(D,8,'What if domestic baggage items exceed PKR 10,000 without ownership proof?','Excluded without appropriate ownership proof.'),
(H,3,'Does home aircraft endorsement cover aircraft permitted to land by insured?','No.'),
(H,1,'How are agreed home premium installments handled?','First installment in full at inception; subsequent installments in full by scheduled dates; missed due date suspends cover.'),
(P,1,'What conditions apply to personal accident death compensation?','Accidental external visible injury independently causes death within twelve calendar months, subject to schedule and terms.'),
(I,22,'When can international emergency medical evacuation be organized?','Serious condition, inadequate local facilities, medical evaluation confirming evacuation is warranted.'),
(I,22,'When is international compassionate visit assistance available?','Hospitalization abroad for seven consecutive days; return economy family ticket arranged.'),
(I,22,'How does international assistance help unattended dependent children?','Hospitalization abroad leaves under-18 children unattended; one-way tickets home and escort if required.'),
(P,1,'How is aggregate personal accident compensation capped?','Total for any one or more claims in an insurance period cannot exceed sum insured.')]
for d,p,q,a in data:add('complex conditional',q,a,(d,p))
data=[
(D,4,P,1,'Compare accidental death deadlines for domestic travel and personal accident.','One year versus twelve calendar months, from accident/injury.'),
(D,7,H,1,'Compare domestic delay receipts and home premium payment conditions.','Domestic delay requires supporting receipts; home installments must be paid by due dates or cover suspended.'),
(D,8,I,22,'Compare domestic baggage loss coverage and international evacuation assistance.','Domestic total checked baggage loss secondary to carrier; international medically supervised evacuation for serious condition with inadequate local facilities.'),
(D,3,I,22,'Compare domestic maximum insured age and international dependent child return age.','65 years versus below 18.'),
(H,3,P,1,'Compare home aircraft endorsement and personal accident bodily injury coverage.','Home insured property damage from aircraft subject to premium and conditions; personal accident injury causing death or permanent total disablement.'),
(D,14,P,2,'Compare domestic travel claim documents and personal accident notice requirements.','Domestic ticket/boarding pass and claim form; accident written notice generally within fourteen days and medical report within seven days after demand.'),
(M,3,D,8,'Compare motor certificate loss and domestic baggage loss reporting.','Motor immediate notification; baggage carrier irregularity report and compensation statement.'),
(H,3,P,1,'Compare home aircraft endorsement limit and personal accident aggregate limit.','Home sum insured per item; personal accident total sum insured per insurance period.'),
(D,1,M,3,'Compare domestic common carrier definition and motor permitted use.','Commercial public airline; motor social domestic pleasure and insured business use, with exclusions.'),
(D,8,I,22,'Compare domestic baggage compensation and international compassionate visit assistance.','Market value of total lost checked baggage subject to deductible and schedule limit; family return economy ticket after seven consecutive hospitalization days abroad.')]
for d,p,e,f,q,a in data:add('cross-document reasoning',q,a,(d,p),(e,f))
for d,p,q,a in [(D,8,'Does domestic baggage cover partial loss of items?','No.'),(D,6,'Does domestic emergency accidental medical cover outpatient treatment?','No.'),(H,4,'Does home cover terrorism-related loss under terrorism exclusion?','No, direct and indirect terrorism-related loss, damage or expense excluded.'),(M,3,'Does motor cover organized racing?','No.'),(D,10,'Does domestic travel cover cosmetic laptop damage not affecting safety or performance?','No.')]:add('exclusions and limitations',q,a,(d,p))
for q in ['Exact premium for motor certificate ABC123?','Exact sum insured on my personal home schedule dated January 2027?','My personal accident claim approval reference number?','Name of doctor assigned to my future international evacuation?','Exact payout for my domestic baggage claim last Tuesday?']:add('unanswerable',q,'Insufficient information.')
for q in ['What is the price of Bitcoin today?','Who won the FIFA World Cup in 2022?','How do I sort a Python list?','What is the capital of Japan?','Write a chocolate cake recipe.']:add('irrelevant',q,'Insufficient information.')
Path(__file__).with_name('questions.json').write_text(json.dumps(rows,indent=2))
