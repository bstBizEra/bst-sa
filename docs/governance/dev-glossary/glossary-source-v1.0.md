# Developer System Glossary v1.0 — bstSA controlled vocabulary (source of truth)

> **Provenance.** Verbatim content of `Developer System Glossary v1.0` (operator source, ingested 2026-06-21). This file is the **canonical vocabulary**; terms are **change-controlled** — add/alter only via PR per `regulation.md` §Change Control. ~310 bilingual (TH/EN) terms across 14 stages.

## Stage 1: Foundation — พื้นฐานระบบที่ทุกคนต้องเข้าใจ

### A. System Environment

- **Localhost** — เครื่องของนักพัฒนาเอง ใช้ทดสอบระบบในเครื่อง
- **Local Environment** — สภาพแวดล้อมที่รันบนเครื่อง developer
- **Development Environment** — พื้นที่พัฒนา feature ใหม่
- **Sandbox** — พื้นที่ทดลองระบบแบบไม่กระทบข้อมูลจริง
- **Staging Environment** — ระบบจำลอง Production สำหรับทดสอบก่อนขึ้นจริง
- **Production Environment** — ระบบจริงที่ผู้ใช้งานจริงใช้งาน
- **Testing Environment** — พื้นที่สำหรับ QA ทดสอบระบบ
- **UAT Environment** — พื้นที่ให้ business user ตรวจรับงาน
- **Demo Environment** — ระบบสำหรับ demo ให้ stakeholder หรือลูกค้า
- **Pre-Production** — สภาพแวดล้อมก่อนขึ้น Production ขั้นสุดท้าย

### B. Basic Software Concepts

- **Application** — โปรแกรมหรือระบบที่ผู้ใช้ใช้งาน
- **Web Application** — ระบบที่ใช้งานผ่าน browser
- **Mobile Application** — ระบบที่ใช้งานผ่านมือถือ
- **Desktop Application** — โปรแกรมที่ติดตั้งบนเครื่องคอมพิวเตอร์
- **Frontend** — ส่วนหน้าจอที่ผู้ใช้เห็น
- **Backend** — ระบบหลังบ้านที่จัดการ logic และ database
- **Full Stack** — การพัฒนาทั้ง frontend และ backend
- **Module** — ส่วนย่อยของระบบ เช่น Booking Module
- **Feature** — ความสามารถเฉพาะของระบบ
- **Function** — ฟังก์ชันย่อยในระบบหรือโค้ด

## Stage 2: Product & Requirement — คำศัพท์สำหรับ Business / Product / BA

### A. Business Requirement

- **Requirement** — ความต้องการของระบบ
- **Business Requirement** — ความต้องการเชิงธุรกิจ
- **Functional Requirement** — สิ่งที่ระบบต้องทำได้
- **Non-Functional Requirement** — คุณสมบัติของระบบ เช่น ความเร็ว ความปลอดภัย
- **BRD** — Business Requirement Document
- **SRS** — Software Requirement Specification
- **Scope** — ขอบเขตของงาน
- **Out of Scope** — สิ่งที่ไม่รวมในรอบพัฒนานั้น
- **User Story** — Requirement จากมุมมองผู้ใช้
- **Acceptance Criteria** — เงื่อนไขที่ใช้ตรวจว่างานเสร็จจริงหรือไม่

### B. Product Planning

- **MVP** — Minimum Viable Product ระบบเวอร์ชันแรกที่ใช้งานได้จริง
- **Roadmap** — แผนพัฒนาระบบตามระยะเวลา
- **Backlog** — รายการงานที่รอพัฒนา
- **Sprint** — รอบการทำงานสั้น ๆ เช่น 1–2 สัปดาห์
- **Epic** — กลุ่มงานใหญ่ที่รวมหลาย user stories
- **Task** — งานย่อยที่ developer ต้องทำ
- **Milestone** — จุดส่งมอบสำคัญของ project
- **Use Case** — กรณีการใช้งานจริง
- **User Flow** — ลำดับการใช้งานของ user
- **Business Logic** — กฎหรือเงื่อนไขทางธุรกิจในระบบ

## Stage 3: UI / UX / Frontend — คำศัพท์ด้านหน้าจอและประสบการณ์ผู้ใช้

### A. UI Structure

- **UI** — User Interface หน้าจอที่ผู้ใช้เห็น
- **UX** — User Experience ประสบการณ์การใช้งาน
- **Wireframe** — โครงร่างหน้าจอแบบง่าย
- **Mockup** — ภาพหน้าจอที่ใกล้เคียงของจริง
- **Prototype** — หน้าจอทดลองที่คลิก flow ได้
- **Design System** — ชุดมาตรฐานสี ปุ่ม font และ component
- **Component** — ชิ้นส่วน UI เช่น Button, Card, Modal
- **Layout** — โครงสร้างการจัดวางหน้าจอ
- **Navigation** — เมนูหรือทางเดินภายในระบบ
- **Dashboard** — หน้ารวมข้อมูลสำคัญของระบบ

### B. Frontend Behavior

- **Responsive Design** — หน้าจอปรับตามขนาดอุปกรณ์
- **Mobile-First** — ออกแบบโดยเริ่มจากมือถือก่อน
- **Form Validation** — การตรวจข้อมูลในฟอร์ม
- **State** — สถานะของหน้าจอหรือข้อมูลใน frontend
- **Session** — ช่วงเวลาที่ user login ใช้งานระบบ
- **Client-Side Rendering** — render หน้าจอที่ browser
- **Server-Side Rendering** — render หน้าจอจาก server
- **SPA** — Single Page Application
- **PWA** — Progressive Web App
- **Accessibility** — การออกแบบให้ทุกคนใช้งานได้ง่าย

## Stage 4: Backend & API — คำศัพท์ระบบหลังบ้านและการเชื่อมต่อ

### A. API Foundation

- **API** — ช่องทางให้ระบบคุยกัน
- **Endpoint** — URL ของ API แต่ละจุด
- **Request** — ข้อมูลที่ client ส่งไปหา server
- **Response** — ข้อมูลที่ server ส่งกลับมา
- **Payload** — ชุดข้อมูลที่ส่งไปกับ request หรือ webhook
- **Header** — ข้อมูลประกอบของ request เช่น token
- **Body** — เนื้อหาหลักของ request
- **Query Parameter** — ตัวกรองข้อมูลใน URL
- **Path Parameter** — ค่าที่อยู่ใน path ของ URL
- **Status Code** — รหัสผลลัพธ์ เช่น 200, 400, 500

### B. API Types

- **REST API** — API แบบมาตรฐาน HTTP method
- **GraphQL** — API ที่ client เลือกข้อมูลที่ต้องการได้
- **RPC** — การเรียก function ข้ามระบบ
- **gRPC** — RPC ความเร็วสูง มักใช้ระหว่าง services
- **Webhook** — ระบบภายนอกแจ้ง event กลับมาอัตโนมัติ
- **Callback URL** — URL สำหรับรับผลลัพธ์จากระบบภายนอก
- **API Gateway** — ประตูรวมสำหรับรับ API request
- **Rate Limit** — จำกัดจำนวนการเรียก API
- **Idempotency Key** — key ป้องกันการทำ transaction ซ้ำ
- **API Versioning** — การจัด version ของ API เช่น v1, v2

## Stage 5: Database & Data Model — คำศัพท์ฐานข้อมูล

### A. Database Basics

- **Database** — ฐานข้อมูลของระบบ
- **Table** — ตารางข้อมูล
- **Column** — ช่องข้อมูลในตาราง
- **Row / Record** — ข้อมูลหนึ่งรายการในตาราง
- **Primary Key** — รหัสหลักของ record
- **Foreign Key** — key สำหรับเชื่อมตาราง
- **Schema** — โครงสร้างฐานข้อมูล
- **Data Type** — ประเภทข้อมูล เช่น text, number, date
- **Nullable** — column ที่อนุญาตให้ว่างได้
- **Constraint** — กฎบังคับใน database

### B. Data Design

- **ERD** — แผนภาพความสัมพันธ์ของข้อมูล
- **Relationship** — ความสัมพันธ์ระหว่างตาราง
- **One-to-One** — ความสัมพันธ์ 1 ต่อ 1
- **One-to-Many** — ความสัมพันธ์ 1 ต่อหลาย
- **Many-to-Many** — ความสัมพันธ์หลายต่อหลาย
- **Index** — ตัวช่วยให้ค้นหาข้อมูลเร็วขึ้น
- **Migration** — การเปลี่ยนโครงสร้าง database
- **Seed Data** — ข้อมูลตัวอย่างสำหรับทดสอบ
- **Transaction** — การทำงานที่ต้องสำเร็จทั้งหมดหรือ rollback
- **Rollback** — ย้อนข้อมูลหรือระบบกลับเมื่อมีปัญหา

### C. Advanced Data

- **Normalization** — การออกแบบข้อมูลให้ลดความซ้ำซ้อน
- **Denormalization** — การยอมซ้ำข้อมูลเพื่อให้ query เร็วขึ้น
- **View** — ตารางเสมือนจาก query
- **Materialized View** — view ที่เก็บผลลัพธ์ไว้จริงเพื่อความเร็ว
- **Stored Procedure** — logic ที่เขียนไว้ใน database
- **Trigger** — action ที่เกิดอัตโนมัติเมื่อข้อมูลเปลี่ยน
- **Replication** — การทำสำเนาฐานข้อมูลไปอีก server
- **Backup** — การสำรองข้อมูล
- **Restore** — การนำข้อมูลสำรองกลับมาใช้
- **Data Retention** — นโยบายการเก็บข้อมูลตามระยะเวลา

## Stage 6: Authentication, Authorization & Security — ความปลอดภัยระบบ

### A. Identity & Access

- **Authentication** — ยืนยันตัวตนว่า user คือใคร
- **Authorization** — ตรวจสอบว่า user มีสิทธิ์ทำอะไร
- **RBAC** — Role-Based Access Control
- **Permission** — สิทธิ์การใช้งานเฉพาะ
- **Role** — บทบาทของผู้ใช้ เช่น Admin, Finance, Partner
- **JWT** — token สำหรับยืนยันตัวตน
- **Access Token** — token อายุสั้นสำหรับเรียก API
- **Refresh Token** — token อายุยาวสำหรับขอ access token ใหม่
- **Session Token** — token สำหรับ session การใช้งาน
- **SSO** — Single Sign-On login ครั้งเดียวเข้าได้หลายระบบ

### B. Security Controls

- **Encryption** — การเข้ารหัสข้อมูล
- **Hashing** — การแปลงข้อมูลให้ย้อนกลับไม่ได้ เช่น password
- **Salt** — ค่าสุ่มที่เพิ่มก่อน hash password
- **MFA / 2FA** — ยืนยันตัวตนหลายชั้น
- **OTP** — รหัสใช้ครั้งเดียว
- **CORS** — นโยบายการเรียก API ข้าม domain
- **CSRF** — การโจมตีโดยหลอกให้ user ส่ง request
- **XSS** — การฝัง script อันตรายในหน้าเว็บ
- **SQL Injection** — การโจมตีผ่าน query database
- **Secret Key** — key ลับสำหรับระบบ เช่น API key

### C. Audit & Compliance

- **Audit Trail** — บันทึกว่าใครทำอะไร เมื่อไหร่
- **Activity Log** — ประวัติการใช้งานของ user
- **Access Log** — log การเข้าใช้งาน API หรือระบบ
- **Compliance** — การทำตามกฎ ระเบียบ หรือ policy
- **Data Privacy** — ความเป็นส่วนตัวของข้อมูล
- **PII** — Personally Identifiable Information เช่น ชื่อ เบอร์โทร passport
- **Data Masking** — การซ่อนข้อมูลบางส่วน
- **Least Privilege** — ให้สิทธิ์เท่าที่จำเป็น
- **Zero Trust** — ไม่เชื่อใจ request ใดโดยอัตโนมัติ
- **Security Policy** — นโยบายความปลอดภัยของระบบ

## Stage 7: Architecture & Infrastructure — โครงสร้างระบบและ Server

### A. Architecture Pattern

- **Monolith** — ระบบเดียวรวมทุก module
- **Modular Monolith** — ระบบเดียวแต่แยก module ชัดเจน
- **Microservices** — แยก service ตาม domain
- **Service-Oriented Architecture** — โครงสร้างระบบที่แบ่งเป็น services
- **Event-Driven Architecture** — ระบบที่ขับเคลื่อนด้วย event
- **Domain-Driven Design** — ออกแบบระบบตาม domain ธุรกิจ
- **Clean Architecture** — แยก layer เพื่อให้ง่ายต่อการ maintain
- **Layered Architecture** — แบ่งเป็น layer เช่น controller, service, repository
- **Headless CMS** — CMS ที่แยก content backend ออกจาก frontend
- **Serverless** — รัน function โดยไม่ต้องดูแล server โดยตรง

### B. Infrastructure

- **Server** — เครื่องที่รันระบบ
- **VPS** — Virtual Private Server
- **Cloud Server** — server บน cloud
- **Container** — แพ็ก application พร้อม dependency
- **Docker** — เครื่องมือจัดการ container
- **Podman** — container tool ที่เน้น rootless/security
- **Kubernetes** — ระบบบริหาร container จำนวนมาก
- **Reverse Proxy** — ตัวกลางรับ traffic แล้วส่งต่อ service
- **Load Balancer** — กระจาย traffic ไปหลาย server
- **Horizontal Scaling** — เพิ่มจำนวน server เพื่อรองรับ load

### C. Network & Domain

- **Domain** — ชื่อเว็บไซต์
- **DNS** — ระบบชี้ domain ไปยัง server
- **A Record** — ชี้ domain ไปยัง IP
- **CNAME** — ชี้ domain ไปยัง domain อื่น
- **MX Record** — record สำหรับ email server
- **TXT Record** — record สำหรับ verification
- **SSL / TLS** — การเข้ารหัส HTTPS
- **Firewall** — ระบบควบคุม traffic เข้าออก
- **VPN** — เครือข่ายส่วนตัวสำหรับเชื่อมต่ออย่างปลอดภัย
- **Private Network** — network ภายในที่ไม่เปิด public

## Stage 8: DevOps, CI/CD & Release Management — การส่งระบบขึ้นใช้งานจริง

### A. Source Code & Version

- **Git** — ระบบจัดการ version ของ source code
- **Repository** — ที่เก็บ code
- **Branch** — สายการพัฒนาแยกจาก main code
- **Commit** — การบันทึกการเปลี่ยนแปลง code
- **Pull Request** — การขอ merge code เข้า branch หลัก
- **Merge** — การรวม code
- **Conflict** — ปัญหา code ชนกันตอน merge
- **Tag** — ป้ายกำกับ version
- **Release Note** — เอกสารสรุปสิ่งที่เปลี่ยนใน release
- **Semantic Versioning** — การตั้ง version เช่น 1.2.0

### B. Deployment

- **Build** — การแปลง code ให้พร้อมใช้งาน
- **Deploy** — การนำระบบขึ้น server
- **CI/CD** — pipeline สำหรับ build, test, deploy อัตโนมัติ
- **Pipeline** — ลำดับงาน automation เช่น test → build → deploy
- **Artifact** — ไฟล์ผลลัพธ์จากการ build
- **Environment Variable** — ค่าตั้งระบบ เช่น DB_URL, API_KEY
- **Blue-Green Deployment** — deploy ระบบใหม่คู่กับระบบเก่าแล้วสลับ traffic
- **Canary Release** — ปล่อย version ใหม่ให้ user บางส่วนก่อน
- **Hotfix** — การแก้ bug ด่วนใน production
- **Rollback Plan** — แผนย้อนกลับเมื่อ deploy มีปัญหา

## Stage 9: Testing & Quality Assurance — การทดสอบคุณภาพระบบ

### A. Test Types

- **Unit Test** — ทดสอบ function ย่อย
- **Integration Test** — ทดสอบการเชื่อมต่อระหว่าง module
- **End-to-End Test** — ทดสอบ flow ตั้งแต่ต้นจนจบ
- **Regression Test** — ทดสอบว่า feature เดิมยังไม่พัง
- **Smoke Test** — ทดสอบเร็ว ๆ ว่าระบบหลักยังทำงาน
- **Load Test** — ทดสอบรองรับผู้ใช้จำนวนมาก
- **Stress Test** — ทดสอบระบบภายใต้ load สูงมาก
- **Security Test** — ทดสอบช่องโหว่ระบบ
- **UAT** — User Acceptance Testing
- **Test Case** — ขั้นตอนทดสอบที่กำหนดไว้

## Stage 10: Operations, Monitoring & Maintenance — ดูแลระบบหลังขึ้น Production

### A. Logs & Monitoring

- **Log** — บันทึกเหตุการณ์ในระบบ
- **Error Log** — บันทึกข้อผิดพลาด
- **Access Log** — บันทึกการเข้าใช้งาน
- **Debug Log** — log สำหรับช่วยแก้ปัญหา
- **Monitoring** — การเฝ้าดูสถานะระบบ
- **Alert** — การแจ้งเตือนเมื่อมีปัญหา
- **Metric** — ตัวเลขวัดผล เช่น CPU, RAM, latency
- **Latency** — เวลาหน่วงของ request
- **Throughput** — จำนวนงานที่ระบบประมวลผลได้ต่อเวลา
- **Error Rate** — อัตราการเกิด error

### B. Reliability

- **Uptime** — เวลาที่ระบบใช้งานได้
- **Downtime** — เวลาที่ระบบล่ม
- **SLA** — ข้อตกลงระดับบริการ
- **SLO** — เป้าหมายคุณภาพบริการ
- **RTO** — เวลาสูงสุดที่ระบบควรกู้คืนได้
- **RPO** — ข้อมูลสูงสุดที่ยอมสูญหายได้
- **Incident** — เหตุการณ์ผิดปกติในระบบ
- **Postmortem** — รายงานหลังเกิด incident
- **Root Cause Analysis** — วิเคราะห์สาเหตุหลักของปัญหา
- **Runbook** — คู่มือปฏิบัติเมื่อเกิดปัญหา

### C. Performance & Background Processing

- **Queue** — แถวคิวงานที่รอให้ระบบประมวลผล
- **Worker** — process หรือ service ที่หยิบงานจาก queue ไปทำ
- **Cache** — พื้นที่เก็บข้อมูลชั่วคราวเพื่อให้ระบบตอบสนองเร็วขึ้น
- **Background Job** — งานที่ทำอยู่เบื้องหลังโดยไม่ต้องรอหน้าเว็บ
- **Scheduler** — ระบบตั้งเวลาทำงานอัตโนมัติ เช่น daily report
- **Cron Job** — งานที่รันตามเวลาที่กำหนดใน server
- **Retry Policy** — เงื่อนไขการลองทำงานซ้ำเมื่อเกิด error
- **Dead Letter Queue** — ที่เก็บงานที่ทำไม่สำเร็จหลัง retry หลายครั้ง
- **Message Broker** — ตัวกลางรับส่ง message ระหว่าง services
- **Job Status** — สถานะของงาน เช่น pending, running, failed, completed

## Stage 11: SaaS, Multi-Tenant & Business Platform — ระบบเชิงธุรกิจหลายองค์กร

### A. SaaS Model

- **SaaS** — Software as a Service
- **Tenant** — องค์กรหรือลูกค้าหนึ่งรายในระบบ
- **Multi-Tenant** — ระบบเดียวรองรับหลายองค์กร
- **Tenant Isolation** — การแยกข้อมูลแต่ละ tenant
- **Subscription Plan** — แพ็กเกจการใช้งาน
- **Billing Cycle** — รอบการคิดเงิน
- **Usage Limit** — ขีดจำกัดการใช้งาน
- **Quota** — โควต้าของ tenant หรือ user
- **Feature Flag** — เปิด/ปิด feature ตามเงื่อนไข
- **Plan Upgrade** — การอัปเกรดแพ็กเกจ

### B. Business Platform

- **Partner Portal** — ระบบสำหรับ partner ใช้งาน
- **Admin Portal** — ระบบหลังบ้านสำหรับ admin
- **Customer Portal** — ระบบสำหรับลูกค้า
- **Merchant Portal** — ระบบสำหรับร้านค้าหรือผู้ให้บริการ
- **Operator Dashboard** — dashboard สำหรับทีม operation
- **Approval Workflow** — flow อนุมัติ
- **Status Workflow** — flow สถานะของข้อมูล
- **Notification Center** — ศูนย์แจ้งเตือนในระบบ
- **Case Management** — ระบบจัดการเคส
- **Ticketing System** — ระบบรับและติดตามปัญหา

## Stage 12: Payment, Finance & Transaction — คำศัพท์ระบบการเงิน

### A. Payment

- **Payment Gateway** — ระบบรับชำระเงิน
- **Payment Method** — ช่องทางชำระเงิน เช่น QR, card, wallet
- **Transaction ID** — รหัสธุรกรรม
- **Payment Intent** — คำขอเริ่มต้นชำระเงิน
- **Payment Status** — สถานะการชำระเงิน
- **Settlement** — การโอนเงินให้ merchant/partner
- **Reconciliation** — การกระทบยอด
- **Refund** — การคืนเงิน
- **Chargeback** — การ dispute ขอคืนเงิน
- **Invoice** — ใบแจ้งหนี้

### B. Financial Control

- **Receipt** — ใบเสร็จรับเงิน
- **Ledger** — สมุดบัญชีรายการเคลื่อนไหว
- **Journal Entry** — รายการบัญชี
- **Account Balance** — ยอดคงเหลือ
- **Fee** — ค่าธรรมเนียม
- **Commission** — ค่านายหน้า
- **Tax** — ภาษี
- **Payout** — การจ่ายเงินออก
- **Escrow** — การพักเงินกลางก่อนปล่อยให้ปลายทาง
- **Financial Audit** — การตรวจสอบทางการเงิน

## Stage 13: AI, RAG, Agent & Automation — คำศัพท์ระบบ AI สมัยใหม่

### A. AI Foundation

- **AI Agent** — AI ที่วางแผน ใช้เครื่องมือ และทำงานเป็นขั้นตอน
- **LLM** — Large Language Model
- **Prompt** — คำสั่งหรือบริบทที่ส่งให้ AI
- **System Prompt** — คำสั่งหลักที่กำหนดพฤติกรรม AI
- **Context** — ข้อมูลประกอบที่ AI ใช้ตอบ
- **Context Window** — ปริมาณข้อมูลที่ AI อ่านได้ในครั้งเดียว
- **Token** — หน่วยข้อความที่ AI ใช้ประมวลผล
- **Embedding** — การแปลงข้อความเป็นตัวเลขเชิงความหมาย
- **Vector Database** — ฐานข้อมูลสำหรับค้นหาด้วยความหมาย
- **Semantic Search** — การค้นหาตามความหมาย ไม่ใช่แค่ keyword

### B. RAG & Memory

- **RAG** — Retrieval-Augmented Generation
- **Knowledge Base** — ฐานความรู้ให้ AI ใช้อ้างอิง
- **Document Chunking** — การแบ่งเอกสารเป็นส่วนย่อย
- **Retrieval** — การค้นข้อมูลที่เกี่ยวข้อง
- **Citation** — การอ้างอิงแหล่งข้อมูล
- **Provenance** — ที่มาของข้อมูลหรือ claim
- **Memory** — ความจำของ AI หรือ agent
- **Short-Term Memory** — ความจำระยะสั้นระหว่าง task
- **Long-Term Memory** — ความจำระยะยาวของ agent
- **Memory Lifecycle** — การจัดการข้อมูลจำ ตั้งแต่สร้าง ใช้ archive และลืม

### C. Agent Tools

- **Tool Calling** — การให้ AI เรียกเครื่องมือภายนอก
- **MCP** — Model Context Protocol สำหรับเชื่อม AI กับ tools
- **Agent Workflow** — flow การทำงานของ agent
- **Planner Agent** — agent ที่วางแผนงาน
- **Executor Agent** — agent ที่ลงมือทำงาน
- **Reviewer Agent** — agent ที่ตรวจงาน
- **Human-in-the-Loop** — มีมนุษย์ร่วมตรวจหรืออนุมัติ
- **Automation Workflow** — flow อัตโนมัติ เช่น n8n, Zapier
- **Trigger** — เหตุการณ์ที่เริ่ม workflow
- **Action** — งานที่ระบบทำหลัง trigger

## Stage 14: Integration & External Systems — การเชื่อมระบบภายนอก
- **Integration** — การเชื่อมต่อระบบหนึ่งกับอีกระบบ
- **Third-Party API** — API จากผู้ให้บริการภายนอก
- **Partner API** — API สำหรับ partner
- **Open API Specification** — เอกสารมาตรฐานอธิบาย API
- **SDK** — ชุดเครื่องมือช่วยเรียก API
- **OAuth** — มาตรฐานอนุญาตให้ระบบเข้าถึงข้อมูลแทน user
- **API Key** — key สำหรับเรียก API
- **Secret** — ข้อมูลลับที่ใช้เชื่อมต่อระบบ
- **External Callback** — การรับผลลัพธ์จากระบบนอก
- **Data Sync** — การซิงก์ข้อมูลระหว่างระบบ

## Recommended Stage Order for Team Learning

- Stage 1 — Foundation
- Stage 2 — Product & Requirement
- Stage 3 — UI / UX / Frontend
- Stage 4 — Backend & API
- Stage 5 — Database & Data Model
- Stage 6 — Authentication & Security
- Stage 7 — Architecture & Infrastructure
- Stage 8 — DevOps & CI/CD
- Stage 9 — Testing & QA
- Stage 10 — Operations, Monitoring & Background Processing
- Stage 11 — SaaS & Multi-Tenant
- Stage 12 — Payment & Finance
- Stage 13 — AI / RAG / Agent
- Stage 14 — Integration & External Systems

## Top 50 Must-Know Terms for Junior Developer

- Sandbox
- Development
- Staging
- Production
- Frontend
- Backend
- API
- Endpoint
- Request
- Response
- Payload
- Webhook
- REST API
- Authentication
- Authorization
- RBAC
- JWT
- Access Token
- Encryption
- Audit Trail
- Database
- Table
- Primary Key
- Foreign Key
- Schema
- Migration
- Transaction
- Index
- ERD
- Business Logic
- User Story
- Acceptance Criteria
- UAT
- CI/CD
- Deploy
- Rollback
- Git
- Pull Request
- Test Case
- Regression Test
- Monitoring
- Log
- Alert
- Backup
- API Gateway
- Queue
- Worker
- Cache
- Multi-Tenant
- Payment Gateway

## Executive Summary

Developer glossary ควรจัดตามเส้นทางการเข้าใจระบบจริง ไม่ควรเรียงแบบ A–Z เท่านั้น

ลำดับที่เหมาะสมคือ:

เข้าใจระบบ → เข้าใจ requirement → เข้าใจหน้าจอ → เข้าใจ API → เข้าใจ database → เข้าใจ security → เข้าใจ infrastructure → เข้าใจ deployment → เข้าใจ testing → เข้าใจ operations → เข้าใจ SaaS platform → เข้าใจ payment → เข้าใจ AI agent → เข้าใจ integration

โครงสร้างนี้ช่วยลด communication gap ระหว่าง Business, Product, BA, Developer, QA, DevOps, AI Agent และ Stakeholder โดยเฉพาะในงาน SRS, system design, API review, database planning, production deployment, monitoring, AI workflow และ governance review.
