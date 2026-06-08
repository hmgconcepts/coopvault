// CoopVault Mobile App — React Native / Expo
// File: mobile/App.js
// Run: npx expo start

import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, ScrollView, TouchableOpacity, TextInput,
  StyleSheet, StatusBar, SafeAreaView, ActivityIndicator,
  Alert, Animated, Dimensions, RefreshControl, Modal,
  KeyboardAvoidingView, Platform, FlatList
} from 'react-native';

const { width: W, height: H } = Dimensions.get('window');

// ── Theme ─────────────────────────────────────────────────────────────────────
const T = {
  navy:   '#0f1f3d',
  gold:   '#c9a84c',
  green:  '#1a6b4a',
  red:    '#b83232',
  cream:  '#f5f0e8',
  border: '#e5ddd0',
  muted:  '#6b7280',
  white:  '#ffffff',
  bg:     '#f5f0e8',
};

// ── Mock data ─────────────────────────────────────────────────────────────────
const MOCK_MEMBER = {
  id: 'm1', member_id: 'COOP-2025-0001',
  first_name: 'Adaeze', last_name: 'Okafor',
  savings_balance: 450000, total_contributed: 540000,
  tier: 'regular', status: 'active',
};
const MOCK_LOAN = {
  loan_number: 'LOAN-2026-0003', principal_amount: 500000,
  outstanding_balance: 342500, monthly_payment: 46667,
  status: 'active', next_due: '17 May 2026', progress: 38.8,
};
const MOCK_TXNS = [
  { id: 't1', type: 'savings_credit',  amount: 50000,  balance_after: 450000, date: '14 May 2026', desc: 'May contribution' },
  { id: 't2', type: 'interest_credit', amount: 1875,   balance_after: 401875, date: '01 May 2026', desc: 'Monthly interest' },
  { id: 't3', type: 'dividend_credit', amount: 12500,  balance_after: 350000, date: '01 Apr 2026', desc: 'Q1 2026 Dividend' },
  { id: 't4', type: 'savings_credit',  amount: 50000,  balance_after: 337500, date: '14 Apr 2026', desc: 'April contribution' },
  { id: 't5', type: 'savings_credit',  amount: 50000,  balance_after: 287500, date: '14 Mar 2026', desc: 'March contribution' },
];
const MOCK_NOTIFS = [
  { id: 'n1', title: 'Savings Posted',         msg: '₦50,000 posted. Balance: ₦450,000', read: false, time: '10:30 AM' },
  { id: 'n2', title: 'Repayment Due in 3 Days',msg: '₦46,667 for LOAN-2026-0003',         read: false, time: 'Yesterday' },
  { id: 'n3', title: 'Dividend Credited',       msg: '₦12,500 Q1 2026 dividend posted',   read: true,  time: '01 Apr' },
];

// ── Helpers ───────────────────────────────────────────────────────────────────
const fmt = (n) => '₦' + Number(n || 0).toLocaleString('en-NG');

// ── Components ────────────────────────────────────────────────────────────────
const Btn = ({ label, onPress, variant = 'primary', style }) => (
  <TouchableOpacity
    onPress={onPress}
    activeOpacity={0.8}
    style={[
      styles.btn,
      variant === 'primary'  && { backgroundColor: T.navy  },
      variant === 'gold'     && { backgroundColor: T.gold  },
      variant === 'outline'  && { backgroundColor: 'transparent', borderWidth: 1.5, borderColor: T.navy },
      variant === 'danger'   && { backgroundColor: T.red   },
      variant === 'green'    && { backgroundColor: T.green },
      style,
    ]}
  >
    <Text style={[
      styles.btnText,
      variant === 'outline' && { color: T.navy },
      variant === 'gold'    && { color: T.navy },
    ]}>{label}</Text>
  </TouchableOpacity>
);

const Card = ({ children, style }) => (
  <View style={[styles.card, style]}>{children}</View>
);

const KPICard = ({ label, value, dark, accent }) => (
  <View style={[
    styles.kpi,
    dark   && { backgroundColor: T.navy },
    accent && { backgroundColor: T.gold },
    !dark && !accent && { backgroundColor: T.white, borderWidth: 1, borderColor: T.border },
  ]}>
    <Text style={[styles.kpiLabel, dark ? { color: 'rgba(255,255,255,0.5)' } : accent ? { color: 'rgba(15,31,61,0.6)' } : { color: T.muted }]}>{label}</Text>
    <Text style={[styles.kpiValue, dark ? { color: T.white } : accent ? { color: T.navy } : { color: T.navy }]}>{value}</Text>
  </View>
);

const Badge = ({ status }) => {
  const cfg = {
    active:   { bg: '#d1fae5', text: '#065f46' },
    pending:  { bg: '#fef3c7', text: '#92400e' },
    approved: { bg: '#d1fae5', text: '#065f46' },
    rejected: { bg: '#fee2e2', text: '#991b1b' },
  }[status] || { bg: '#f3f4f6', text: '#374151' };
  return (
    <View style={{ backgroundColor: cfg.bg, paddingHorizontal: 8, paddingVertical: 3, borderRadius: 20 }}>
      <Text style={{ color: cfg.text, fontSize: 10, fontWeight: '700' }}>{status?.toUpperCase()}</Text>
    </View>
  );
};

// ══════════════════════════════════════════════════════════════════════════════
// SCREENS
// ══════════════════════════════════════════════════════════════════════════════

// ── Login Screen ──────────────────────────────────────────────────────────────
const LoginScreen = ({ onLogin }) => {
  const [email, setEmail] = useState('');
  const [pass,  setPass]  = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = () => {
    setLoading(true);
    setTimeout(() => { setLoading(false); onLogin(); }, 1200);
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}>
      <ScrollView contentContainerStyle={styles.loginContainer} keyboardShouldPersistTaps="handled">
        {/* Logo */}
        <View style={styles.logoBox}>
          <View style={styles.logoIcon}><Text style={styles.logoIconText}>CV</Text></View>
          <Text style={styles.logoTitle}>CoopVault</Text>
          <Text style={styles.logoSub}>COOPERATIVE PLATFORM</Text>
        </View>

        {/* Form */}
        <Card style={styles.loginCard}>
          <Text style={styles.loginHeading}>Sign in</Text>
          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>EMAIL ADDRESS</Text>
            <TextInput
              style={styles.input}
              value={email}
              onChangeText={setEmail}
              placeholder="adaeze@email.com"
              placeholderTextColor={T.muted}
              keyboardType="email-address"
              autoCapitalize="none"
            />
          </View>
          <View style={styles.inputGroup}>
            <Text style={styles.inputLabel}>PASSWORD</Text>
            <TextInput
              style={styles.input}
              value={pass}
              onChangeText={setPass}
              placeholder="Enter your password"
              placeholderTextColor={T.muted}
              secureTextEntry
            />
          </View>
          <Btn
            label={loading ? 'Signing in…' : 'Sign In'}
            onPress={handleLogin}
            style={{ marginTop: 8 }}
          />
          <View style={styles.demoBox}>
            <Text style={styles.demoTitle}>Demo credentials</Text>
            <Text style={styles.demoText}>adaeze@email.com / any password</Text>
          </View>
        </Card>
      </ScrollView>
    </KeyboardAvoidingView>
  );
};

// ── Overview (Home) Screen ────────────────────────────────────────────────────
const OverviewScreen = ({ onNavigate }) => {
  const [refreshing, setRefreshing] = useState(false);
  const onRefresh = () => { setRefreshing(true); setTimeout(() => setRefreshing(false), 1000); };

  return (
    <ScrollView
      style={styles.screen}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={T.gold}/>}
    >
      {/* Hero balance card */}
      <View style={styles.heroCard}>
        <View style={styles.heroDecor1}/><View style={styles.heroDecor2}/>
        <Text style={styles.heroLabel}>SAVINGS BALANCE</Text>
        <Text style={styles.heroBalance}>{fmt(MOCK_MEMBER.savings_balance)}</Text>
        <Text style={styles.heroMemberId}>{MOCK_MEMBER.member_id} · {MOCK_MEMBER.first_name} {MOCK_MEMBER.last_name}</Text>
        <View style={styles.heroStats}>
          {[['Contributed', fmt(MOCK_MEMBER.total_contributed)], ['Interest', '₦14,250'], ['Dividends', '₦28,750']].map(([l, v]) => (
            <View key={l} style={styles.heroStat}>
              <Text style={styles.heroStatLabel}>{l}</Text>
              <Text style={styles.heroStatValue}>{v}</Text>
            </View>
          ))}
        </View>
      </View>

      {/* Quick actions */}
      <View style={styles.quickActions}>
        {[
          { label: 'Save Online', icon: '💳', screen: 'pay' },
          { label: 'My Loans',    icon: '📋', screen: 'loans' },
          { label: 'Withdraw',    icon: '💸', screen: 'withdraw' },
          { label: 'Calculator',  icon: '🧮', screen: 'calculator' },
        ].map(a => (
          <TouchableOpacity key={a.label} style={styles.quickBtn} onPress={() => onNavigate(a.screen)} activeOpacity={0.8}>
            <Text style={styles.quickIcon}>{a.icon}</Text>
            <Text style={styles.quickLabel}>{a.label}</Text>
          </TouchableOpacity>
        ))}
      </View>

      {/* Active loan */}
      <Card style={{ marginHorizontal: 16, marginTop: 8 }}>
        <Text style={styles.sectionTitle}>Active Loan</Text>
        <View style={styles.loanRow}>
          <View>
            <Text style={styles.loanNumber}>{MOCK_LOAN.loan_number}</Text>
            <Text style={styles.loanOutstanding}>{fmt(MOCK_LOAN.outstanding_balance)}</Text>
            <Text style={styles.loanSub}>outstanding of {fmt(MOCK_LOAN.principal_amount)}</Text>
          </View>
          <Badge status="active"/>
        </View>
        <View style={styles.progressRow}>
          <View style={styles.progressBar}>
            <View style={[styles.progressFill, { width: `${MOCK_LOAN.progress}%` }]}/>
          </View>
          <Text style={styles.progressPct}>{MOCK_LOAN.progress}%</Text>
        </View>
        <View style={styles.dueAlert}>
          <Text style={styles.dueAlertText}>⏰ Next payment: {fmt(MOCK_LOAN.monthly_payment)} due {MOCK_LOAN.next_due}</Text>
        </View>
      </Card>

      {/* Recent activity */}
      <Card style={{ marginHorizontal: 16, marginTop: 12, marginBottom: 24 }}>
        <View style={styles.cardHeader}>
          <Text style={styles.sectionTitle}>Recent Activity</Text>
          <TouchableOpacity onPress={() => onNavigate('savings')}><Text style={styles.seeAll}>See all</Text></TouchableOpacity>
        </View>
        {MOCK_TXNS.slice(0, 4).map(t => {
          const cr = t.type.includes('credit');
          return (
            <View key={t.id} style={styles.txnRow}>
              <View style={[styles.txnDot, { backgroundColor: cr ? '#d1fae5' : '#fee2e2' }]}>
                <Text style={{ fontSize: 14 }}>{cr ? '↑' : '↓'}</Text>
              </View>
              <View style={{ flex: 1, marginLeft: 10 }}>
                <Text style={styles.txnDesc}>{t.desc}</Text>
                <Text style={styles.txnDate}>{t.date}</Text>
              </View>
              <Text style={[styles.txnAmount, { color: cr ? T.green : T.red }]}>
                {cr ? '+' : '-'}{fmt(t.amount)}
              </Text>
            </View>
          );
        })}
      </Card>
    </ScrollView>
  );
};

// ── Savings Screen ────────────────────────────────────────────────────────────
const SavingsScreen = () => (
  <ScrollView style={styles.screen}>
    <View style={{ padding: 16 }}>
      <View style={styles.row}>
        <KPICard label="Balance"     value={fmt(450000)} dark style={{ flex: 1, marginRight: 8 }}/>
        <KPICard label="Contributed" value={fmt(540000)} style={{ flex: 1 }}/>
      </View>
      <KPICard label="Interest Earned" value="₦14,250" accent style={{ marginTop: 8 }}/>
    </View>
    <Card style={{ marginHorizontal: 16 }}>
      <Text style={styles.sectionTitle}>Transaction History</Text>
      {MOCK_TXNS.map(t => {
        const cr = t.type.includes('credit');
        return (
          <View key={t.id} style={[styles.txnRow, { borderBottomWidth: 1, borderBottomColor: T.border, paddingVertical: 12 }]}>
            <View style={[styles.txnDot, { backgroundColor: cr ? '#d1fae5' : '#fee2e2' }]}>
              <Text style={{ fontSize: 12 }}>{cr ? '+' : '-'}</Text>
            </View>
            <View style={{ flex: 1, marginLeft: 10 }}>
              <Text style={styles.txnDesc}>{t.desc}</Text>
              <Text style={styles.txnDate}>{t.date} · Bal: {fmt(t.balance_after)}</Text>
            </View>
            <Text style={[styles.txnAmount, { color: cr ? T.green : T.red }]}>
              {cr ? '+' : '-'}{fmt(t.amount)}
            </Text>
          </View>
        );
      })}
    </Card>
    <View style={{ height: 24 }}/>
  </ScrollView>
);

// ── Loans Screen ──────────────────────────────────────────────────────────────
const LoansScreen = ({ onNavigate }) => (
  <ScrollView style={styles.screen}>
    <Card style={{ margin: 16 }}>
      <View style={styles.cardHeader}>
        <Text style={styles.sectionTitle}>Active Loan</Text>
        <Badge status="active"/>
      </View>
      <Text style={[styles.loanNumber, { marginTop: 8 }]}>{MOCK_LOAN.loan_number}</Text>
      <Text style={[styles.heroBalance, { color: T.navy, fontSize: 28, marginTop: 4 }]}>{fmt(MOCK_LOAN.principal_amount)}</Text>
      {[
        ['Outstanding',    fmt(MOCK_LOAN.outstanding_balance)],
        ['Monthly Payment',fmt(MOCK_LOAN.monthly_payment)],
        ['Next Due',       MOCK_LOAN.next_due],
      ].map(([l, v]) => (
        <View key={l} style={styles.detailRow}>
          <Text style={styles.detailLabel}>{l}</Text>
          <Text style={styles.detailValue}>{v}</Text>
        </View>
      ))}
      <View style={{ marginTop: 12 }}>
        <Text style={styles.inputLabel}>REPAYMENT PROGRESS</Text>
        <View style={styles.progressBar}>
          <View style={[styles.progressFill, { width: `${MOCK_LOAN.progress}%` }]}/>
        </View>
        <Text style={[styles.txnDate, { textAlign: 'right', marginTop: 4 }]}>{MOCK_LOAN.progress}% repaid</Text>
      </View>
    </Card>

    <View style={{ paddingHorizontal: 16, gap: 10 }}>
      <Btn label="Pay Repayment Online" onPress={() => onNavigate('pay')} variant="gold"/>
      <Btn label="Apply for New Loan"   onPress={() => {}} variant="outline"/>
      <Btn label="Loan Calculator"      onPress={() => onNavigate('calculator')} variant="outline"/>
    </View>

    <Card style={{ margin: 16 }}>
      <Text style={styles.sectionTitle}>Repayment Schedule (next 4)</Text>
      {[1,2,3,4].map(i => (
        <View key={i} style={[styles.txnRow, { borderBottomWidth: 1, borderBottomColor: T.border, paddingVertical: 12 }]}>
          <View style={[styles.txnDot, { backgroundColor: i <= 3 ? '#d1fae5' : '#fef3c7' }]}>
            <Text style={{ fontSize: 11, fontWeight: '700', color: i <= 3 ? T.green : '#92400e' }}>{i}</Text>
          </View>
          <View style={{ flex: 1, marginLeft: 10 }}>
            <Text style={styles.txnDesc}>0{i} {['Mar','Apr','May','Jun'][i-1]} 2026</Text>
            <Text style={styles.txnDate}>{i <= 3 ? '✅ Paid' : '⏳ Upcoming'}</Text>
          </View>
          <Text style={styles.txnAmount}>{fmt(46667)}</Text>
        </View>
      ))}
    </Card>
    <View style={{ height: 24 }}/>
  </ScrollView>
);

// ── Calculator Screen ─────────────────────────────────────────────────────────
const CalculatorScreen = () => {
  const [principal, setPrincipal] = useState('500000');
  const [rate,      setRate]      = useState('12');
  const [tenor,     setTenor]     = useState('12');
  const [result,    setResult]    = useState(null);

  const calculate = () => {
    const P = parseFloat(principal.replace(/,/g, ''));
    const r = parseFloat(rate) / 100 / 12;
    const n = parseInt(tenor);
    if (!P || !n) return;
    const emi   = r === 0 ? P/n : (P * r * Math.pow(1+r,n)) / (Math.pow(1+r,n)-1);
    const total = emi * n;
    const interest = total - P;
    setResult({ emi: Math.round(emi), total: Math.round(total), interest: Math.round(interest) });
  };

  return (
    <ScrollView style={styles.screen} keyboardShouldPersistTaps="handled">
      <Card style={{ margin: 16 }}>
        <Text style={styles.sectionTitle}>Loan Calculator</Text>
        {[
          ['Loan Amount (₦)', principal, setPrincipal, 'numeric'],
          ['Annual Rate (%)',  rate,      setRate,      'numeric'],
          ['Tenor (months)',   tenor,     setTenor,     'numeric'],
        ].map(([label, val, setter, kbd]) => (
          <View key={label} style={styles.inputGroup}>
            <Text style={styles.inputLabel}>{label}</Text>
            <TextInput
              style={styles.input} value={val} onChangeText={setter}
              keyboardType={kbd} placeholderTextColor={T.muted}
            />
          </View>
        ))}
        <Btn label="Calculate" onPress={calculate} style={{ marginTop: 8 }}/>
      </Card>

      {result && (
        <Card style={{ marginHorizontal: 16 }}>
          <Text style={styles.sectionTitle}>Results</Text>
          {[
            ['Monthly Payment',   fmt(result.emi),      true],
            ['Total Interest',    fmt(result.interest), false],
            ['Total Repayable',   fmt(result.total),    false],
          ].map(([l, v, highlight]) => (
            <View key={l} style={styles.detailRow}>
              <Text style={styles.detailLabel}>{l}</Text>
              <Text style={[styles.detailValue, highlight && { color: T.gold, fontSize: 16, fontWeight: '800' }]}>{v}</Text>
            </View>
          ))}
        </Card>
      )}
      <View style={{ height: 24 }}/>
    </ScrollView>
  );
};

// ── Pay Online Screen ─────────────────────────────────────────────────────────
const PayScreen = () => {
  const [amount,  setAmount]  = useState('');
  const [purpose, setPurpose] = useState('savings_contribution');
  const [provider,setProvider]= useState('paystack');
  const [done,    setDone]    = useState(false);

  const handlePay = () => {
    if (!amount || parseFloat(amount) < 100) {
      Alert.alert('Invalid Amount', 'Minimum payment is ₦100');
      return;
    }
    // In production: call PaymentService.initiate() → open payment_url in browser
    Alert.alert(
      '✅ Payment Link Ready',
      `A secure payment link for ${fmt(parseFloat(amount))} has been generated. You will be redirected to ${provider === 'paystack' ? 'Paystack' : 'Flutterwave'} to complete payment.`,
      [{ text: 'Open Payment Page', onPress: () => setDone(true) }, { text: 'Cancel' }]
    );
  };

  if (done) return (
    <View style={[styles.screen, { alignItems: 'center', justifyContent: 'center', padding: 32 }]}>
      <Text style={{ fontSize: 48 }}>✅</Text>
      <Text style={[styles.sectionTitle, { textAlign: 'center', marginTop: 16 }]}>Payment Initiated</Text>
      <Text style={[styles.txnDate, { textAlign: 'center', marginTop: 8 }]}>
        Your payment is being processed. Your savings will be updated automatically once confirmed.
      </Text>
      <Btn label="Return Home" onPress={() => setDone(false)} style={{ marginTop: 24 }}/>
    </View>
  );

  return (
    <ScrollView style={styles.screen} keyboardShouldPersistTaps="handled">
      <Card style={{ margin: 16 }}>
        <Text style={styles.sectionTitle}>Pay Online</Text>
        <Text style={[styles.txnDate, { marginBottom: 16 }]}>Secure payment via Paystack or Flutterwave</Text>

        <View style={styles.inputGroup}>
          <Text style={styles.inputLabel}>PURPOSE</Text>
          {[
            ['savings_contribution', '💰 Savings Contribution'],
            ['loan_repayment',       '📋 Loan Repayment'],
            ['welfare_levy',         '🤝 Welfare Levy'],
          ].map(([val, label]) => (
            <TouchableOpacity key={val} onPress={() => setPurpose(val)} style={styles.radioRow} activeOpacity={0.7}>
              <View style={[styles.radio, purpose === val && styles.radioSelected]}/>
              <Text style={styles.radioLabel}>{label}</Text>
            </TouchableOpacity>
          ))}
        </View>

        <View style={styles.inputGroup}>
          <Text style={styles.inputLabel}>PAYMENT PROVIDER</Text>
          <View style={styles.segControl}>
            {[['paystack','Paystack'],['flutterwave','Flutterwave']].map(([val, label]) => (
              <TouchableOpacity key={val} onPress={() => setProvider(val)}
                style={[styles.segBtn, provider === val && styles.segBtnActive]}>
                <Text style={[styles.segBtnText, provider === val && { color: T.white }]}>{label}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        <View style={styles.inputGroup}>
          <Text style={styles.inputLabel}>AMOUNT (₦)</Text>
          <TextInput
            style={styles.input} value={amount} onChangeText={setAmount}
            keyboardType="numeric" placeholder="e.g. 50000" placeholderTextColor={T.muted}
          />
        </View>

        <Btn label={`Pay ${amount ? fmt(parseFloat(amount.replace(/,/g,''))) : 'Now'}`} onPress={handlePay} variant="gold" style={{ marginTop: 8 }}/>

        <View style={styles.demoBox}>
          <Text style={styles.demoTitle}>🔒 Secure Payment</Text>
          <Text style={styles.demoText}>Your payment is processed securely. CoopVault never stores your card details.</Text>
        </View>
      </Card>
      <View style={{ height: 24 }}/>
    </ScrollView>
  );
};

// ── Notifications Screen ──────────────────────────────────────────────────────
const NotificationsScreen = () => (
  <ScrollView style={styles.screen}>
    <View style={{ padding: 16 }}>
      {MOCK_NOTIFS.map(n => (
        <Card key={n.id} style={{ marginBottom: 10, opacity: n.read ? 0.65 : 1 }}>
          <View style={styles.cardHeader}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              {!n.read && <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: T.gold }}/>}
              <Text style={[styles.txnDesc, { fontWeight: n.read ? '500' : '700' }]}>{n.title}</Text>
            </View>
            <Text style={styles.txnDate}>{n.time}</Text>
          </View>
          <Text style={[styles.txnDate, { marginTop: 4 }]}>{n.msg}</Text>
        </Card>
      ))}
    </View>
  </ScrollView>
);

// ── Profile Screen ────────────────────────────────────────────────────────────
const ProfileScreen = ({ onLogout }) => (
  <ScrollView style={styles.screen}>
    <Card style={{ margin: 16 }}>
      <View style={styles.profileHeader}>
        <View style={styles.avatar}><Text style={styles.avatarText}>AO</Text></View>
        <View>
          <Text style={styles.profileName}>Adaeze Okafor</Text>
          <Text style={styles.loanNumber}>COOP-2025-0001</Text>
          <Badge status="active"/>
        </View>
      </View>
      {[
        ['Phone',        '08031234567'],
        ['Email',        'adaeze@email.com'],
        ['Tier',         'Regular'],
        ['Member Since', 'March 2024'],
        ['Branch',       'Lagos Island'],
      ].map(([l, v]) => (
        <View key={l} style={styles.detailRow}>
          <Text style={styles.detailLabel}>{l}</Text>
          <Text style={styles.detailValue}>{v}</Text>
        </View>
      ))}
    </Card>

    <View style={{ paddingHorizontal: 16, gap: 10 }}>
      {[
        ['🔑 Change Password', 'outline'],
        ['🛡️ Two-Factor Auth',  'outline'],
        ['🎁 My Referral Code', 'outline'],
      ].map(([label, variant]) => (
        <Btn key={label} label={label} variant={variant} onPress={() => Alert.alert(label, 'Feature available in full app')}/>
      ))}
      <Btn label="Log Out" variant="danger" onPress={onLogout}/>
    </View>
    <View style={{ height: 32 }}/>
  </ScrollView>
);

// ── Bottom Tab Bar ────────────────────────────────────────────────────────────
const TABS = [
  { id: 'home',          label: 'Home',    icon: '🏠' },
  { id: 'savings',       label: 'Savings', icon: '💰' },
  { id: 'loans',         label: 'Loans',   icon: '📋' },
  { id: 'notifications', label: 'Alerts',  icon: '🔔' },
  { id: 'profile',       label: 'Profile', icon: '👤' },
];

const TabBar = ({ active, onTab, unread }) => (
  <View style={styles.tabBar}>
    {TABS.map(t => (
      <TouchableOpacity key={t.id} onPress={() => onTab(t.id)} style={styles.tabBtn} activeOpacity={0.7}>
        <View>
          <Text style={styles.tabIcon}>{t.icon}</Text>
          {t.id === 'notifications' && unread > 0 && (
            <View style={styles.badge}><Text style={styles.badgeText}>{unread}</Text></View>
          )}
        </View>
        <Text style={[styles.tabLabel, active === t.id && { color: T.gold, fontWeight: '700' }]}>{t.label}</Text>
      </TouchableOpacity>
    ))}
  </View>
);

// ══════════════════════════════════════════════════════════════════════════════
// ROOT APP
// ══════════════════════════════════════════════════════════════════════════════
export default function App() {
  const [authed, setAuthed] = useState(false);
  const [tab,    setTab]    = useState('home');
  const [subScreen, setSub] = useState(null);

  const navigate = (screen) => setSub(screen);
  const goBack   = ()        => setSub(null);

  if (!authed) return (
    <SafeAreaView style={{ flex: 1, backgroundColor: T.navy }}>
      <StatusBar barStyle="light-content" backgroundColor={T.navy}/>
      <LoginScreen onLogin={() => setAuthed(true)}/>
    </SafeAreaView>
  );

  const renderMain = () => {
    if (subScreen === 'calculator') return <CalculatorScreen/>;
    if (subScreen === 'pay')        return <PayScreen/>;
    switch (tab) {
      case 'home':          return <OverviewScreen onNavigate={navigate}/>;
      case 'savings':       return <SavingsScreen/>;
      case 'loans':         return <LoansScreen onNavigate={navigate}/>;
      case 'notifications': return <NotificationsScreen/>;
      case 'profile':       return <ProfileScreen onLogout={() => setAuthed(false)}/>;
      default:              return <OverviewScreen onNavigate={navigate}/>;
    }
  };

  const titles = { home:'Overview', savings:'My Savings', loans:'My Loans', notifications:'Notifications', profile:'Profile', calculator:'Loan Calculator', pay:'Pay Online' };

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: T.bg }}>
      <StatusBar barStyle="light-content" backgroundColor={T.navy}/>
      {/* Header */}
      <View style={styles.header}>
        {subScreen ? (
          <TouchableOpacity onPress={goBack}><Text style={styles.backBtn}>← Back</Text></TouchableOpacity>
        ) : (
          <View style={styles.headerLeft}>
            <View style={styles.headerLogo}><Text style={{ color: T.navy, fontWeight:'900', fontSize:12 }}>CV</Text></View>
            <Text style={styles.headerTitle}>CoopVault</Text>
          </View>
        )}
        <Text style={styles.headerPage}>{titles[subScreen || tab]}</Text>
        <TouchableOpacity onPress={() => { setSub(null); setTab('notifications'); }}>
          <Text style={{ fontSize: 20 }}>🔔</Text>
        </TouchableOpacity>
      </View>
      {/* Content */}
      <View style={{ flex: 1 }}>{renderMain()}</View>
      {/* Tab bar */}
      {!subScreen && <TabBar active={tab} onTab={(t) => { setTab(t); setSub(null); }} unread={2}/>}
    </SafeAreaView>
  );
}

// ══════════════════════════════════════════════════════════════════════════════
// STYLES
// ══════════════════════════════════════════════════════════════════════════════
const styles = StyleSheet.create({
  screen:           { flex: 1, backgroundColor: T.bg },
  card:             { backgroundColor: T.white, borderRadius: 16, padding: 16, shadowColor: '#000', shadowOffset:{width:0,height:2}, shadowOpacity:0.06, shadowRadius:8, elevation:3 },
  btn:              { borderRadius: 12, paddingVertical: 14, alignItems: 'center', justifyContent: 'center' },
  btnText:          { color: T.white, fontSize: 15, fontWeight: '700' },
  kpi:              { borderRadius: 14, padding: 16, marginBottom: 0 },
  kpiLabel:         { fontSize: 10, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 6 },
  kpiValue:         { fontSize: 20, fontWeight: '800' },

  // Login
  loginContainer:   { flexGrow: 1, backgroundColor: T.navy, padding: 24, justifyContent: 'center' },
  logoBox:          { alignItems: 'center', marginBottom: 32 },
  logoIcon:         { width: 64, height: 64, borderRadius: 16, backgroundColor: T.gold, alignItems: 'center', justifyContent: 'center', marginBottom: 12 },
  logoIconText:     { color: T.navy, fontSize: 22, fontWeight: '900' },
  logoTitle:        { color: T.white, fontSize: 36, fontWeight: '900', letterSpacing: -1 },
  logoSub:          { color: 'rgba(255,255,255,0.35)', fontSize: 11, letterSpacing: 3, marginTop: 4 },
  loginCard:        { padding: 24 },
  loginHeading:     { fontSize: 22, fontWeight: '800', color: T.navy, marginBottom: 20 },
  inputGroup:       { marginBottom: 16 },
  inputLabel:       { fontSize: 10, fontWeight: '700', color: T.muted, textTransform: 'uppercase', letterSpacing: 1, marginBottom: 6 },
  input:            { borderWidth: 1.5, borderColor: T.border, borderRadius: 10, paddingHorizontal: 14, paddingVertical: 12, fontSize: 15, color: T.navy, backgroundColor: T.white },
  demoBox:          { marginTop: 16, padding: 12, backgroundColor: T.cream, borderRadius: 10 },
  demoTitle:        { fontSize: 12, fontWeight: '700', color: T.navy, marginBottom: 4 },
  demoText:         { fontSize: 12, color: T.muted },

  // Hero
  heroCard:         { backgroundColor: T.navy, margin: 16, borderRadius: 20, padding: 20, overflow: 'hidden' },
  heroDecor1:       { position: 'absolute', width: 120, height: 120, borderRadius: 60, backgroundColor: 'rgba(201,168,76,0.08)', right: -20, top: -20 },
  heroDecor2:       { position: 'absolute', width: 80,  height: 80,  borderRadius: 40, backgroundColor: 'rgba(201,168,76,0.05)', right: 30, bottom: -20 },
  heroLabel:        { color: 'rgba(255,255,255,0.5)', fontSize: 10, fontWeight: '700', letterSpacing: 2, textTransform: 'uppercase' },
  heroBalance:      { color: T.white, fontSize: 34, fontWeight: '900', marginTop: 4, letterSpacing: -1 },
  heroMemberId:     { color: 'rgba(255,255,255,0.4)', fontSize: 12, marginTop: 4 },
  heroStats:        { flexDirection: 'row', marginTop: 16, paddingTop: 16, borderTopWidth: 1, borderTopColor: 'rgba(255,255,255,0.1)', gap: 20 },
  heroStat:         {},
  heroStatLabel:    { color: 'rgba(255,255,255,0.4)', fontSize: 10 },
  heroStatValue:    { color: T.gold, fontSize: 13, fontWeight: '700', marginTop: 2 },

  // Quick actions
  quickActions:     { flexDirection: 'row', paddingHorizontal: 16, gap: 8, marginBottom: 8 },
  quickBtn:         { flex: 1, backgroundColor: T.white, borderRadius: 14, paddingVertical: 14, alignItems: 'center', borderWidth: 1, borderColor: T.border },
  quickIcon:        { fontSize: 20, marginBottom: 4 },
  quickLabel:       { fontSize: 11, fontWeight: '600', color: T.navy },

  // Loan
  loanRow:          { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 },
  loanNumber:       { fontSize: 12, color: T.gold, fontWeight: '700', fontFamily: 'monospace' },
  loanOutstanding:  { fontSize: 22, fontWeight: '800', color: T.navy, marginTop: 4 },
  loanSub:          { fontSize: 11, color: T.muted },
  progressRow:      { flexDirection: 'row', alignItems: 'center', gap: 8 },
  progressBar:      { flex: 1, height: 6, backgroundColor: '#e5e7eb', borderRadius: 3, overflow: 'hidden' },
  progressFill:     { height: 6, backgroundColor: T.green, borderRadius: 3 },
  progressPct:      { fontSize: 11, fontWeight: '700', color: T.green },
  dueAlert:         { marginTop: 10, padding: 10, backgroundColor: '#fef3c7', borderRadius: 10 },
  dueAlertText:     { fontSize: 12, color: '#92400e', fontWeight: '600' },

  // Transactions
  cardHeader:       { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  sectionTitle:     { fontSize: 16, fontWeight: '800', color: T.navy },
  seeAll:           { fontSize: 13, color: T.gold, fontWeight: '600' },
  txnRow:           { flexDirection: 'row', alignItems: 'center', paddingVertical: 8 },
  txnDot:           { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  txnDesc:          { fontSize: 14, fontWeight: '600', color: T.navy },
  txnDate:          { fontSize: 11, color: T.muted, marginTop: 2 },
  txnAmount:        { fontSize: 14, fontWeight: '700', fontFamily: 'monospace' },

  // Detail rows
  detailRow:        { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: T.border },
  detailLabel:      { fontSize: 13, color: T.muted },
  detailValue:      { fontSize: 13, fontWeight: '700', color: T.navy },

  // Profile
  profileHeader:    { flexDirection: 'row', alignItems: 'center', gap: 14, marginBottom: 16 },
  avatar:           { width: 56, height: 56, borderRadius: 16, backgroundColor: T.navy, alignItems: 'center', justifyContent: 'center' },
  avatarText:       { color: T.white, fontSize: 18, fontWeight: '900' },
  profileName:      { fontSize: 18, fontWeight: '800', color: T.navy },

  // Pay screen
  radioRow:         { flexDirection: 'row', alignItems: 'center', paddingVertical: 8, gap: 10 },
  radio:            { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: T.border },
  radioSelected:    { borderColor: T.navy, backgroundColor: T.navy },
  radioLabel:       { fontSize: 14, color: T.navy },
  segControl:       { flexDirection: 'row', backgroundColor: T.cream, borderRadius: 10, padding: 3 },
  segBtn:           { flex: 1, paddingVertical: 8, alignItems: 'center', borderRadius: 8 },
  segBtnActive:     { backgroundColor: T.navy },
  segBtnText:       { fontSize: 13, fontWeight: '600', color: T.muted },

  // Header
  header:           { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 16, paddingVertical: 12, backgroundColor: T.navy },
  headerLeft:       { flexDirection: 'row', alignItems: 'center', gap: 8 },
  headerLogo:       { width: 28, height: 28, borderRadius: 8, backgroundColor: T.gold, alignItems: 'center', justifyContent: 'center' },
  headerTitle:      { color: T.white, fontSize: 16, fontWeight: '800' },
  headerPage:       { color: 'rgba(255,255,255,0.6)', fontSize: 13 },
  backBtn:          { color: T.gold, fontSize: 15, fontWeight: '600' },

  // Tab bar
  tabBar:           { flexDirection: 'row', backgroundColor: T.white, borderTopWidth: 1, borderTopColor: T.border, paddingBottom: Platform.OS === 'ios' ? 16 : 6, paddingTop: 8 },
  tabBtn:           { flex: 1, alignItems: 'center' },
  tabIcon:          { fontSize: 20 },
  tabLabel:         { fontSize: 10, color: T.muted, marginTop: 3, fontWeight: '500' },
  badge:            { position: 'absolute', top: -4, right: -8, backgroundColor: T.red, borderRadius: 8, minWidth: 16, height: 16, alignItems: 'center', justifyContent: 'center' },
  badgeText:        { color: T.white, fontSize: 9, fontWeight: '700' },

  // Row utility
  row:              { flexDirection: 'row', gap: 8 },
});
