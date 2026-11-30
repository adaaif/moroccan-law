"""Articles named by ordinals past ten (law 70.24 on dahir 1.84.177, BO 7478): the lead's list and the quoted headings
read «الحادية عشرة», «العشرون», «الثانية والعشرون» as 11, 20, 22, never as 1, 2 or 3; a repeal «وتعوض كما يلي»
replaces each article it quotes."""
from apps.consolidation.services.instructions import amending

MODIFY = '''تغير وتتمم على النحو التالي أحكام المواد العاشرة والحادية عشرة والثالثة عشرة والحادية والعشرون من الظهير الشريف رقم 1.84.177 الصادر في 6 محرم 1405 (2 أكتوبر 1984) :
«المادة العاشرة.- تضاف .............. تعويضات تكميلية.
«المادة الحادية عشرة.- التعويض ............................. إلى المصاب :
«المادة الثالثة عشرة.- إذا لم .................... المعتمد.»
«المادة الحادية والعشرون.- إذا لم تدفع مقاولة التأمين ................... بغير موجب.»'''

REPLACE = '''تنسخ أحكام المواد السابعة عشرة والعشرون والثانية والعشرون من الظهير الشريف رقم 1.84.177 المعتبر بمثابة قانون السالف الذكر وتعوض كما يلي :
«المادة السابعة عشرة.- يزاد في مجموع الإيرادات الممنوحة عملا بما هو منصوص عليه في هذا الباب.
«المادة العشرون.- يجوز للمصاب أن يقدم طلبا.»
«المادة الثانية والعشرون.- تطبق أحكام المادة 1-279 من القانون رقم 17.99.»'''


def test_a_lead_and_its_headings_past_ten_name_their_own_articles():
    ins = amending.read(MODIFY)
    assert ins.action == 'modify' and ins.target == {'kind': 'dahir', 'number': '1-84-177'}
    assert [a['number'] for a in ins.articles] == ['10', '11', '13', '21']
    assert [(u.label, u.number, u.dotted) for u in ins.units] == [
        ('المادة العاشرة', '10', True), ('المادة الحادية عشرة', '11', True), ('المادة الثالثة عشرة', '13', True),
        ('المادة الحادية والعشرون', '21', True)]


def test_a_repeal_that_quotes_new_words_replaces_each_article():
    ins = amending.read(REPLACE)
    assert ins.action == 'replace'
    assert [a['number'] for a in ins.articles] == ['17', '20', '22']
    assert [u.number for u in ins.units] == ['17', '20', '22']
    assert ins.units[0].lines == ['يزاد في مجموع الإيرادات الممنوحة عملا بما هو منصوص عليه في هذا الباب.']
