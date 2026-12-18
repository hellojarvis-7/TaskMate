"""Fictional business profiles for the ten local seed accounts."""

PROFILES = {
    'provider1': (
        'Deep House Cleaning', 'Home Cleaning Specialist', 'Baneshwor Home Care', 5,
        'I clean occupied homes around New Baneshwor. I start with the kitchen and bathrooms, then work through the rooms you want me to prioritize.',
        'Kitchen degreasing, bathroom descaling, floor care',
        'For a quote, include the number of rooms and mention any heavy grease or scale buildup.',
    ),
    'provider2': (
        'Sofa Steam Wash', 'Upholstery Cleaning Technician', 'Koteshwor Fabric Care', 6,
        'I clean fabric sofas and dining chairs in Koteshwor. Before treating a stain, I check the care label and test a hidden patch of fabric.',
        'Fabric assessment, spot treatment, steam extraction',
        'Send a photo of the fabric and the seat count. Drying time depends on ventilation and fabric thickness.',
    ),
    'provider3': (
        'Deep House Cleaning', 'Move-in Cleaning Specialist', 'Boudha Fresh Start', 7,
        'Most of my work is preparing flats for new tenants in Boudha. I focus on empty cupboards, window tracks and corners that are hard to reach once furniture arrives.',
        'Move-in cleaning, cabinet interiors, window tracks',
        'Please mention whether the flat is furnished and whether water and electricity are available.',
    ),
    'provider4': (
        'Sofa Steam Wash', 'Furniture Care Specialist', 'Maharajgunj Sofa Care', 8,
        'I work on sectional sofas, armchairs and removable cushions around Maharajgunj. Tell me about old stains or previous treatments so I can plan the cleaning.',
        'Sectional sofas, cushion cleaning, fabric-safe stain treatment',
        'Quotes account for the number of seats, loose cushions and fabric condition.',
    ),
    'provider5': (
        'Deep House Cleaning', 'Residential Deep Cleaner', 'Kalanki Room Care', 4,
        'I help households in Kalanki catch up on deep cleaning. I can concentrate on a single room or plan a full clean around your household routine.',
        'Dust removal, tile and grout cleaning, balcony cleaning',
        'List the rooms you want cleaned and any surfaces that need special care.',
    ),
    'provider6': (
        'Air Conditioning Repair', 'AC Service Technician', 'Patan Cooling Works', 10,
        'I diagnose split AC units that leak, make unusual noises or struggle to cool a room. I explain the fault and discuss parts costs before starting repairs.',
        'Split AC diagnostics, condensate drainage, airflow checks',
        'Include the model number, any error code and whether the outdoor unit is accessible.',
    ),
    'provider7': (
        'Electrical Wiring Repair', 'Residential Electrician', 'Jawalakhel Electrical Works', 8,
        'I trace wiring faults in homes and small offices around Jawalakhel. I check the affected circuit and explain which fittings or wiring need attention.',
        'Circuit fault tracing, switch replacement, socket repairs',
        'Describe which rooms are affected and when the problem first appeared.',
    ),
    'provider8': (
        'Emergency Plumbing', 'Plumbing Repair Technician', 'Thimi Pipe Care', 6,
        'I handle leaking joints, broken taps and blocked drains around Thimi. For urgent requests I confirm my earliest arrival time before you accept the quote.',
        'Leak tracing, pipe joints, tap and drain repairs',
        'A photo of the affected area helps identify the fittings needed for the visit.',
    ),
    'provider9': (
        'Fan Repair', 'Fan Repair Specialist', 'Kirtipur Fan Workshop', 5,
        'I repair ceiling, pedestal and exhaust fans in Kirtipur. I check for mechanical wear and electrical faults when a fan slows down, rattles or stops starting.',
        'Bearing replacement, capacitor testing, fan balancing',
        'Mention the fan type, brand and mounting height when requesting a visit.',
    ),
    'provider10': (
        'Geyser Repair', 'Water Heater Technician', 'Sallaghari Water Heating Services', 7,
        'I inspect electric geysers that heat slowly, cut out or leak. I check the thermostat, element and seals and discuss repair options before replacing parts.',
        'Electric geyser diagnostics, thermostat checks, element replacement',
        'Please include the heater capacity, brand and a description of the fault.',
    ),
}


def profile_fields(account, service):
    expected, title, company, radius, bio, skills, description = PROFILES[account['username']]
    area = f"{account['area']}, {account['city']}"
    if expected != service:
        # Catalogues with fewer services can assign a different trade.
        title = f'{service} Specialist'
        company = f"{account['first_name']} {account['last_name']} Home Services"
        bio = f'I offer {service.lower()} around {area}. I confirm the scope and cost before each visit.'
        skills = service
        description = 'Tell me what needs attention and when you would like a visit.'
    return dict(
        professional_title=title, company_name=company, service_radius_km=radius,
        service_area=area, bio=bio, skills=skills, company_description=description,
        company_address=area, company_phone_number=account['phone_number'],
        company_email=f"{account['first_name']}.{account['last_name']}@example.com".lower(),
    )
