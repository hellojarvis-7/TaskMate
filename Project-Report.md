# KaamSathi
## On-Demand Home Services Booking Platform

# PROJECT REPORT

**Submitted By**

| Name             | Roll No | Registration No |
|-----          -  |---------|-----------------|
| Pavitra Pujara   | 15767   | 7-2-547-792023  |
| Rohit Biswokarma |         |                 |

**Program:** Bachelor of Information Management (BIM)

**College:** IMS

**Under the Guidance of:** Rabindra Acharya

**Academic Year:** ______2023____________

---

# ACKNOWLEDGEMENT

We would like to express our sincere gratitude to our project guide, Mr. Rabindra Acharya, for his valuable guidance, suggestions, and support throughout the development of this project.

We are grateful to IMS for providing us with the opportunity to work on this project as part of our Bachelor of Information Management (BIM) studies. This project helped us improve our understanding of web application development, database management, software design, and practical problem-solving.

We would also like to acknowledge the developers and open-source communities behind the technologies and frameworks used in this project, particularly Python, Django, PostgreSQL, HTML, CSS, JavaScript, and Docker.

We began with an existing codebase and worked on understanding, modifying, improving, and extending its functionality to meet the requirements of our KaamSathi project. This development process provided us with valuable practical experience.

Finally, we thank everyone who directly or indirectly supported us during the completion of this project.

---

# ABSTRACT

KaamSathi is an on-demand home services booking platform designed to connect customers with service providers through a web-based application. The platform provides a convenient way for customers to find services, describe their problems, upload photographs, request appointments, and receive quotations from service providers.

The system provides separate interfaces and dashboards for customers, service providers, and administrators. Customers can select a service, submit a booking request with a problem description and multiple images, and choose a preferred appointment date and time. Service providers can review the submitted requests and provide quotations containing a proposed price and explanation. Customers can then accept or reject the quotations.

The application also supports booking status management, provider profiles and verification, customer reviews, and email-based password recovery. The administrator can manage users, review provider applications, and approve individual services.

The project is developed using Python and the Django web framework, with HTML, CSS, and JavaScript for the frontend. PostgreSQL is used for database management, while Docker and Docker Compose support the application environment.

The main purpose of KaamSathi is to make the home service booking process more organized, convenient, and transparent for both customers and service providers.

---

# TABLE OF CONTENTS

1. Introduction
2. Literature Review
3. Problem Statement
4. Proposed Work
5. Methodology and Technology Stack
6. System Architecture
7. Implementation Details
8. User Experience and Interface Design
9. Testing and Validation
10. Screenshots and Output
11. Results and Discussion
12. Future Work
13. Conclusion
14. References

---

# 1. INTRODUCTION

## 1.1 Background

Finding reliable professionals for household services can be difficult and time-consuming. Customers may need assistance with plumbing, electrical work, painting, appliance repair, cleaning, and other household maintenance activities.

Traditional methods of finding service providers often involve asking for recommendations, making phone calls, and manually comparing prices and availability. These methods can make the process inconvenient and less organized.

KaamSathi aims to simplify this process by providing an online platform where customers can find service providers, submit service requests, receive quotations, and manage their bookings.

The platform also provides service providers with an opportunity to display their profiles, showcase completed work, receive customer requests, and submit quotations.

## 1.2 Objectives

The main objectives of KaamSathi are:

1. To develop a web-based home services booking platform.
2. To provide separate dashboards for customers, service providers, and administrators.
3. To allow customers to browse available service categories.
4. To enable customers to describe problems and upload multiple photographs.
5. To provide appointment date and time selection.
6. To allow service providers to review customer requests and submit quotations.
7. To allow customers to accept or reject submitted quotations.
8. To manage booking statuses throughout the service process.
9. To provide provider profiles and a document-based verification workflow.
10. To support customer reviews and feedback.
11. To implement secure user authentication and email-based password recovery.
12. To provide an organized interface for managing service requests.

## 1.3 Scope of the Project

KaamSathi focuses on connecting customers and service providers through an organized booking and quotation process.

The scope includes:

- Customer registration and login.
- Service provider registration and profile management.
- Administrator management.
- Service category browsing.
- Service booking requests.
- Multiple image uploads.
- Appointment scheduling.
- Provider quotations.
- Quotation acceptance and rejection.
- Booking status management.
- Provider application review and service verification.
- Customer reviews and feedback.
- Email-based password recovery.

The application is designed as a web-based platform and can be further enhanced with additional features in the future.

---

# 2. LITERATURE REVIEW

## 2.1 Overview of Web-Based Service Platforms

Web-based service platforms help customers connect with professionals who provide different types of services. These platforms reduce the need for traditional manual searching and provide a centralized environment for discovering services.

Online service marketplaces commonly include user registration, service listings, provider profiles, booking management, and customer feedback.

KaamSathi follows a similar concept while focusing on an organized request and quotation workflow.

## 2.2 Existing Service Platforms

Platforms such as Urban Company and TaskRabbit demonstrate how digital platforms can connect customers with service professionals.

These platforms provide useful examples of service discovery, provider information, booking management, and customer feedback.

KaamSathi uses these general concepts as a reference while implementing its own service booking and quotation workflow.

## 2.3 Proposed Improvements

KaamSathi focuses on the following improvements:

- Customers can describe their problems before requesting a service.
- Customers can upload multiple photographs to explain the issue.
- Service providers can review the submitted information before preparing a quotation.
- Quotations include a proposed price and explanation.
- Customers can accept or reject quotations.
- Booking information and statuses can be managed through the platform.
- Providers can submit service qualifications for administrator review.

These features aim to improve communication and transparency between customers and service providers.

---

# 3. PROBLEM STATEMENT

Finding suitable home service providers can be challenging because customers often depend on manual searching, personal recommendations, and direct communication.

Customers may also find it difficult to explain household problems without photographs or receive a clear price estimate before agreeing to a service.

Service providers need an organized way to receive requests, understand customer problems, communicate proposed prices, and manage their work.

Therefore, there is a need for a centralized web application that can:

1. Connect customers with service providers.
2. Provide an organized service browsing system.
3. Allow customers to submit detailed service requests.
4. Support multiple image uploads.
5. Provide appointment scheduling.
6. Allow providers to submit quotations.
7. Allow customers to accept or reject quotations.
8. Maintain booking and service information.
9. Support customer reviews and provider verification.
10. Provide administrative management.

KaamSathi is proposed as a solution to these problems.

---

# 4. PROPOSED WORK

## 4.1 Overview of the Proposed System

KaamSathi is a Django-based web application that provides a centralized platform for customers and service providers.

The application uses separate Django applications to organize different parts of the system.

The main Django applications are:

| Django App | Responsibility |
|---|---|
| users | User registration, authentication, roles, and account management |
| services | Service categories and service-related information |
| customers | Customer dashboard, booking requests, and reviews |
| servicers | Provider dashboard, profiles, quotations, and job management |
| notifications | Notification-related functionality |

## 4.2 Main Users of the System

The system has three main user roles.

**1. Customer**

Customers can:
- Register and log in.
- Browse service categories.
- View service providers.
- Submit service requests.
- Describe their problems.
- Upload multiple photographs.
- Select appointment dates and times.
- View provider quotations.
- Accept or reject quotations.
- Track booking statuses.
- Submit reviews and feedback.

**2. Service Provider**

Service providers can:
- Register and manage their accounts.
- Maintain their profiles.
- Submit and track provider applications.
- View customer requests.
- Review uploaded photographs.
- Submit quotations with prices and explanations.
- Manage assigned jobs.
- Update job statuses.

**3. Administrator**

Administrators can:
- Manage user accounts.
- Manage service-related information.
- Review and manage service providers.
- Oversee platform activities.
- Maintain the overall operation of the application.

## 4.3 Proposed Booking and Quotation Process

The proposed system follows this general workflow:

1. A customer logs into KaamSathi.
2. The customer selects a required service.
3. The customer views available service providers.
4. The customer describes the problem.
5. The customer uploads relevant photographs.
6. The customer selects a preferred appointment date and time.
7. The customer submits the booking request.
8. The service provider reviews the request.
9. The service provider submits a quotation.
10. The customer reviews the quotation.
11. The customer accepts or rejects the quotation.
12. The booking status is updated accordingly.
13. The service is completed and the customer can provide feedback.

---

# 5. METHODOLOGY AND TECHNOLOGY STACK

## 5.1 Development Methodology

The project was developed through an iterative development approach.

The development process involved understanding the existing codebase, identifying the required improvements, modifying application components, implementing additional functionality, and testing the updated system.

The major development activities included:

1. Understanding the existing project structure.
2. Studying the Django applications and database models.
3. Improving the user interface.
4. Updating customer and provider workflows.
5. Implementing booking and quotation functionality.
6. Improving account management.
7. Testing the application using different user roles.
8. Running the application using Docker Compose.

The project was improved incrementally rather than being treated as a completely new application developed from scratch.

## 5.2 Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Programming Language | Python | Backend programming |
| Web Framework | Django | Application logic and routing |
| Frontend | HTML | Webpage structure |
| Styling | CSS | User interface design |
| Client-side Programming | JavaScript | Interactive functionality |
| Database | PostgreSQL | Data storage |
| Email | Gmail SMTP | Password recovery emails |
| Containerization | Docker | Application environment |
| Container Management | Docker Compose | Running application services |
| Code Editor | Visual Studio Code | Development and editing |
| Version Control | Git and GitHub | Source code management |

## 5.3 Explanation of Technologies

**Python**

Python is used as the main programming language for backend development.

**Django**

Django is a high-level Python web framework that provides URL routing, database integration, authentication, templates, and other tools required for web application development.

**HTML**

HTML is used to structure the webpages and their content.

**CSS**

CSS is used to style the application and improve its visual appearance.

**JavaScript**

JavaScript is used to support interactive features and client-side behaviour.

**PostgreSQL**

PostgreSQL is used as the relational database management system for storing application data.

**Docker**

Docker provides a containerized environment for running the application and its dependencies.

**Docker Compose**

Docker Compose is used to manage the application's containers and related services.

**Gmail SMTP**

Gmail SMTP is configured to support email delivery for the password recovery functionality.

**Git and GitHub**

Git is used for version control, while GitHub provides online source code storage and collaboration.

---

# 6. SYSTEM ARCHITECTURE

## 6.1 Overview

KaamSathi follows a web-based client-server architecture.

Users interact with the application through a web browser. The Django backend processes requests, communicates with the database, and returns the appropriate responses.

The main architectural components are:

1. Presentation Layer
2. Application Layer
3. Database Layer
4. Supporting Services

## 6.2 System Architecture Diagram

```mermaid
flowchart TD
    A[Customer] --> D[Web Browser]
    B[Service Provider] --> D
    C[Administrator] --> D
    D --> E[Django Web Application]
    E --> F[Users App]
    E --> G[Services App]
    E --> H[Customers App]
    E --> I[Servicers App]
    E --> J[Chatbot App]
    E --> K[Notifications App]
    F --> L[(PostgreSQL Database)]
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
    E --> M[Gmail SMTP]
```

## 6.3 Project Structure

The project is organized into multiple Django applications.

The major components include:

- `users/` – User authentication and account management.
- `services/` – Service categories and related information.
- `customers/` – Customer dashboard and booking functionality.
- `servicers/` – Service provider dashboard and management.
- `notifications/` – Notification-related functionality.
- `templates/` – HTML templates.
- `static/` – CSS, JavaScript, and static assets.
- `Dockerfile` – Application container configuration.
- `docker-compose.yml` – Container orchestration configuration.

## 6.4 Database Design

The database stores the information required for the operation of KaamSathi.

The main data areas include:

- User accounts and roles.
- Service categories and service information.
- Customer booking requests.
- Uploaded booking photographs.
- Service provider information.
- Quotations and quotation explanations.
- Booking statuses.
- Reviews and feedback.
- Notification-related information.

The database uses relationships between records to organize and maintain application data.

## 6.5 Booking Workflow Diagram

```mermaid
flowchart TD
    A([Start]) --> B[Customer Login]
    B --> C[Select Service]
    C --> D[View Service Providers]
    D --> E[Describe Problem]
    E --> F[Upload Photographs]
    F --> G[Select Appointment Date and Time]
    G --> H[Submit Booking Request]
    H --> I[Provider Reviews Request]
    I --> J[Provider Sends Quotation]
    J --> K{Customer Decision}
    K -->|Accept| L[Booking Proceeds]
    K -->|Reject| M[Quotation Rejected]
    L --> N[Service Work]
    N --> O[Update Completion Status]
    O --> P[Customer Submits Review]
    P --> Q([End])
    M --> Q
```

## 6.6 Registration and Login Workflow

```mermaid
flowchart TD
    A([Start]) --> B[Open KaamSathi]
    B --> C{Existing Account?}
    C -->|No| D[Register Account]
    D --> E[Select User Role]
    E --> F[Submit Registration]
    C -->|Yes| G[Login]
    F --> G
    G --> H{Authentication Successful?}
    H -->|No| I[Display Error]
    I --> G
    H -->|Yes| J{User Role}
    J -->|Customer| K[Customer Dashboard]
    J -->|Provider| L[Provider Dashboard]
    J -->|Administrator| M[Admin Dashboard]
```

---

# 7. IMPLEMENTATION DETAILS

## 7.1 User Authentication and Account Management

KaamSathi provides account registration and login functionality.

Users can access the application according to their assigned roles. Separate dashboards and access permissions help organize the responsibilities of customers, service providers, and administrators.

The application also includes password recovery functionality using email delivery through Gmail SMTP.

## 7.2 Customer Dashboard

The customer dashboard allows customers to access service-related features and manage their requests.

The main functions include:

- Viewing available services.
- Browsing service providers.
- Creating booking requests.
- Viewing submitted bookings.
- Reviewing quotations.
- Accepting or rejecting quotations.
- Checking booking statuses.
- Managing customer feedback.

## 7.3 Service Booking

Customers can submit service requests by selecting the required service and providing information about their problem.

The booking form supports:

- Problem descriptions.
- Multiple damage photographs.
- Appointment date selection.
- Appointment time selection.
- Relevant booking information.

The system also applies date and time validation to prevent customers from selecting past appointment dates or times.

## 7.4 Multiple Photograph Uploads

One of the important features of KaamSathi is the ability to upload multiple photographs with a booking request.

Customers can upload photographs showing the problem they need assistance with.

These photographs help service providers understand the issue before preparing their quotations.

## 7.5 Service Provider Dashboard

The service provider dashboard provides access to customer requests and job-related functionality.

Providers can:

- View their assigned work.
- Review customer requests.
- View uploaded photographs.
- Maintain their profile information.
- Submit qualifications for each service they offer.
- Submit quotations.
- Manage job statuses.

## 7.6 Quotation Management

KaamSathi uses a quotation-based process instead of relying only on fixed service prices.

After reviewing a customer's request, a service provider can submit a quotation containing:

- Proposed service price.
- Explanation of the proposed work or quotation.

The customer can review the quotation and choose to accept or reject it.

This approach allows the proposed price to reflect the specific problem described by the customer.

## 7.7 Booking Status Management

Booking status management helps customers and service providers understand the progress of a service request.

The application updates booking information according to the actions performed during the booking process.

The status displayed depends on the current stage of the request and the implemented workflow.

## 7.8 Provider Profiles and Portfolio

Service providers can maintain their profile information and display examples of completed work.

The provider verification workflow allows administrators to review profile details and service-specific supporting documents before listing a provider's services.

Images and descriptions of completed projects can provide additional information when customers are choosing a provider.

## 7.9 Customer Reviews and Feedback

KaamSathi supports customer reviews and feedback after service completion.

Customers can provide ratings and written feedback about their experience.

This feature helps maintain information about service quality and provides feedback for service providers.

## 7.10 Email-Based Password Recovery

The application includes a Forgot Password feature.

When users cannot remember their passwords, they can request a password recovery email.

Gmail SMTP is configured to support email delivery for this process.

This functionality improves account recovery and makes account access more convenient.

## 7.11 Administrator Dashboard

The administrator is responsible for managing the overall platform.

Administrative functions include user management and management of service-related information.

The administrator helps maintain the platform and manage user access according to the application's permissions.

## 7.12 Notification Module

KaamSathi includes a Django application for notification-related functionality.

This module organizes notification features within the overall project structure.

Its exact available functions depend on the current implementation of the application.

---

# 8. USER EXPERIENCE AND INTERFACE DESIGN

## 8.1 Design Approach

The user interface of KaamSathi is designed to provide a clear and convenient experience for different types of users.

The application uses separate dashboards to make important functions easier to access.

The design focuses on:

- Clear navigation.
- Organized information.
- Responsive page layouts.
- User-friendly forms.
- Easy access to booking information.
- Clear quotation details.
- Organized provider profiles.

## 8.2 Main Application Screens

The main screens of the application include:

| Screen | Description |
|---|---|
| Landing Page | Introduces KaamSathi and available services |
| Registration Page | Allows users to create accounts |
| Login Page | Provides account authentication |
| Customer Dashboard | Displays customer information and bookings |
| Service Listing | Displays available service categories |
| Provider Profiles | Shows service provider information |
| Booking Form | Allows customers to submit service requests |
| Quotation Section | Displays provider quotations |
| Provider Dashboard | Allows providers to manage requests and jobs |
| Provider Portfolio | Displays completed work examples |
| Admin Dashboard | Provides administrative management |
| Forgot Password | Supports account recovery |

## 8.3 Navigation

The navigation system provides access to the functions available to each user role.

Customers can access customer-related features, service providers can access provider-related functions, and administrators can access management functions.

This separation helps make the application easier to use and manage.

---

# 9. TESTING AND VALIDATION

## 9.1 Testing Approach

Testing was performed during development to check the functionality of different parts of the application.

Manual testing was used to verify the major user workflows, including account access, booking requests, quotation management, and dashboard functionality.

## 9.2 Functional Testing

The following areas were included in functional testing:

1. User registration and login.
2. Customer dashboard access.
3. Service browsing.
4. Provider profile viewing.
5. Booking request submission.
6. Multiple photograph uploads.
7. Appointment date and time validation.
8. Provider request viewing.
9. Quotation submission.
10. Customer quotation acceptance and rejection.
11. Booking status updates.
12. Provider application and service verification.
13. Customer reviews.
14. Forgot Password email functionality.

## 9.3 Access Control Testing

Different user roles were used to check that users could access their respective application features.

The testing focused on:

- Customer access to customer features.
- Provider access to provider features.
- Administrator access to management features.
- Authentication requirements for protected pages.

## 9.4 Test Case Table

| Test Case | Expected Result |
|---|---|
| Customer login | Customer dashboard opens |
| Provider login | Provider dashboard opens |
| Select a service | Relevant service information is displayed |
| Submit booking request | Booking request is created |
| Upload multiple photographs | Uploaded photographs are attached to the request |
| Select a past appointment date | Validation prevents an invalid date |
| Provider submits quotation | Quotation becomes available to the customer |
| Customer accepts quotation | Booking proceeds according to the workflow |
| Customer rejects quotation | Quotation rejection is recorded |
| Submit review | Customer feedback is saved |
| Forgot Password | Password recovery email is sent |

## 9.5 Deployment Testing

Docker Compose was used to run the application environment.

The application was tested through the local development environment to verify that its main pages and workflows were accessible.

---

# 10. SCREENSHOTS AND OUTPUT

Screenshots should be added to this section to demonstrate the actual application.

The following screenshots are recommended:

**Figure 1:** KaamSathi Landing Page

[Insert Landing Page Screenshot]

**Figure 2:** User Registration Page

[Insert Registration Screenshot]

**Figure 3:** Login Page

[Insert Login Screenshot]

**Figure 4:** Customer Dashboard

[Insert Customer Dashboard Screenshot]

**Figure 5:** Service Categories and Provider Listings

[Insert Service Listing Screenshot]

**Figure 6:** Provider Profile

[Insert Provider Profile Screenshot]

**Figure 7:** Customer Booking Form

[Insert Booking Form Screenshot]

**Figure 8:** Multiple Photograph Upload

[Insert Multiple Image Upload Screenshot]

**Figure 9:** Provider Dashboard

[Insert Provider Dashboard Screenshot]

**Figure 10:** Provider Quotation Form

[Insert Quotation Screenshot]

**Figure 11:** Customer Quotation Review

[Insert Accept/Reject Quotation Screenshot]

**Figure 12:** Booking Status

[Insert Booking Status Screenshot]

**Figure 13:** Provider Work Portfolio

[Insert Provider Portfolio Screenshot]

**Figure 14:** Customer Review Section

[Insert Review Screenshot]

**Figure 15:** Forgot Password Page

[Insert Forgot Password Screenshot]

**Figure 16:** Password Recovery Email

[Insert Password Recovery Email Screenshot]

**Figure 17:** Administrator Dashboard

[Insert Admin Dashboard Screenshot]

---

# 11. RESULTS AND DISCUSSION

## 11.1 Results

The KaamSathi project provides a centralized platform for managing home service requests.

The application supports different user roles and provides separate dashboards for customers, service providers, and administrators.

Customers can submit detailed service requests with photographs and appointment information. Providers can review these requests and submit quotations. Customers can then accept or reject the proposed quotations.

The application also includes profile management, provider verification, reviews, booking status management, and email-based password recovery.

## 11.2 Objectives Achieved

| Objective | Result |
|---|---|
| Separate user roles | Implemented |
| Customer dashboard | Implemented |
| Service provider dashboard | Implemented |
| Service browsing | Implemented |
| Booking request management | Implemented |
| Multiple photograph uploads | Implemented |
| Appointment validation | Implemented |
| Provider quotations | Implemented |
| Quotation acceptance and rejection | Implemented |
| Booking status management | Implemented |
| Provider application verification | Implemented |
| Customer reviews | Implemented |
| Email password recovery | Implemented |

## 11.3 Advantages

The major advantages of KaamSathi include:

- Convenient access to home services.
- Organized booking management.
- Better communication between customers and providers.
- Multiple photograph uploads for describing problems.
- Quotation-based pricing.
- Customer control over quotation acceptance.
- Provider profile, business details, and service qualifications.
- Organized booking status tracking.
- Customer feedback and reviews.
- Centralized application management.

## 11.4 Limitations

Although KaamSathi provides important service booking functionality, some additional features could improve the system further.

Possible limitations and improvements include:

- Online payment integration.
- Real-time messaging between customers and providers.
- More advanced notification functionality.
- Additional automated testing.
- Further performance optimization.
- Mobile application development.

Only features that remain unimplemented in the final version should be described as limitations.

---

# 12. FUTURE WORK

The KaamSathi platform can be improved further through the following developments:

| Proposed Feature | Description |
|---|---|
| Online Payment Integration | Allow customers to pay for services through online payment gateways |
| Real-Time Messaging | Provide direct communication between customers and providers |
| Advanced Notifications | Improve notifications for booking and quotation updates |
| Mobile Application | Develop a mobile version of KaamSathi |
| Advanced Search and Filters | Help customers find suitable service providers more easily |
| Analytics and Reporting | Provide more detailed reports about bookings and platform activity |
| Automated Testing | Expand automated testing to improve application reliability |
| Performance Optimization | Improve application performance as the number of users increases |

These features can be considered for future versions depending on project requirements.

---

# 13. CONCLUSION

KaamSathi is an on-demand home services booking platform designed to connect customers with service providers through an organized web application.

The project provides separate dashboards for customers, service providers, and administrators. Customers can browse services, describe their problems, upload multiple photographs, and request appointments. Service providers can review customer requests and submit quotations containing proposed prices and explanations. Customers can accept or reject quotations and follow the progress of their bookings.

Additional functionality includes provider profiles and verification, customer reviews, booking management, and email-based password recovery.

Working on this project provided practical experience in Python, Django, database management, frontend development, application testing, and containerized environments.

The development process also provided experience in understanding an existing codebase, identifying required changes, improving application functionality, and testing the updated system.

Overall, KaamSathi demonstrates how web technologies can be used to create a more organized and convenient platform for home service booking.

---

# 14. REFERENCES

1. Django Software Foundation. Django Documentation. https://docs.djangoproject.com/
2. Python Software Foundation. Python Documentation. https://docs.python.org/
3. PostgreSQL Global Development Group. PostgreSQL Documentation. https://www.postgresql.org/docs/
4. Docker Inc. Docker Documentation. https://docs.docker.com/
5. Docker Inc. Docker Compose Documentation. https://docs.docker.com/compose/
6. MDN Web Docs. HTML, CSS and JavaScript Documentation. https://developer.mozilla.org/
7. Git Documentation. https://git-scm.com/doc
8. GitHub Documentation. https://docs.github.com/
9. Urban Company. https://www.urbancompany.com/
10. TaskRabbit. https://www.taskrabbit.com/
