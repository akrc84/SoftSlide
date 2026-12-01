"""Softslide Plus: one non-consumable in-app product, sold through Google Play Billing.

`Store(on_owned, on_price, on_message)` hides the platform:
- Android: Google Play Billing Library (added by `android.gradle_dependencies` in buildozer.spec),
  called through pyjnius. Billing callbacks arrive on Android threads; every result is handed to the
  Kivy thread with Clock.schedule_once before the game sees it.
- Desktop debug builds (`--debug`): a simulated store, so the purchase flow can be tested.
- Other desktop runs: purchases are unavailable.

Callbacks (always on the Kivy thread):
  on_owned(bool)   whether the player owns Plus (after a purchase, a restore, or a refund)
  on_price(str)    localized price from Google Play, e.g. "€2.00"
  on_message(str, waiting)  a short status line for the player; waiting=True while a purchase is still
                   in progress ("Payment pending..."), False when it ended without Plus ("Purchase cancelled")

Entitlement comes from Google Play (queried on every start), not from the save file.
Play refunds a purchase that isn't acknowledged within 3 days; `_handle` acknowledges every purchase.
"""
from kivy.clock import Clock
from kivy.utils import platform

PRODUCT_ID = "softslide_plus"  # one-time product in Play Console (Monetize -> Products -> One-time products)
OK, USER_CANCELED, ITEM_ALREADY_OWNED = 0, 1, 7  # BillingClient.BillingResponseCode
PURCHASED, PENDING = 1, 2  # Purchase.PurchaseState


def _later(fn, *args):
    Clock.schedule_once(lambda dt: fn(*args))


class Store:
    def __init__(self, on_owned, on_price, on_message, debug=False):
        self.on_owned, self.on_price, self.on_message = on_owned, on_price, on_message
        self.debug = debug
        self.client = None
        self.details = None
        self._listeners = []  # keep Java listener proxies alive while Java holds them
        self.available = False
        self.simulated = False
        if platform == "android":
            try:
                self._start_android()
            except Exception:
                self.client = None
        elif debug:
            self.available = self.simulated = True
            _later(self.on_price, "€2.00")

    # ---------- public ----------
    def buy(self):
        if self.simulated:
            _later(self.on_message, "Simulated purchase (debug build)", True)
            Clock.schedule_once(lambda dt: self.on_owned(True), 0.6)
        elif self.client is not None and self.details is not None:
            self._launch()
        else:
            _later(self.on_message, "Purchases aren't available right now. Try again later.")

    def restore(self):
        if self.client is not None and self.client.isReady():
            self._query_purchases(report=True)
        elif not self.simulated:
            _later(self.on_message, "Couldn't reach Google Play. Try again later.")

    def reset_simulated(self):
        if self.simulated:
            _later(self.on_owned, False)

    # ---------- Android ----------
    def _start_android(self):
        from jnius import PythonJavaClass, autoclass, java_method

        api = "com.android.billingclient.api."
        BillingClient = autoclass(api + "BillingClient")
        PendingPurchasesParams = autoclass(api + "PendingPurchasesParams")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        store = self

        class PurchasesUpdated(PythonJavaClass):
            __javainterfaces__ = ["com/android/billingclient/api/PurchasesUpdatedListener"]
            __javacontext__ = "app"

            @java_method("(Lcom/android/billingclient/api/BillingResult;Ljava/util/List;)V")
            def onPurchasesUpdated(self, result, purchases):
                code = result.getResponseCode()
                if code == OK and purchases is not None:
                    for i in range(purchases.size()):
                        store._handle(purchases.get(i))
                elif code == USER_CANCELED:
                    _later(store.on_message, "Purchase cancelled")
                elif code == ITEM_ALREADY_OWNED:
                    store._query_purchases(report=True)
                else:
                    _later(store.on_message, "The purchase didn't go through. Please try again.")

        class StateListener(PythonJavaClass):
            __javainterfaces__ = ["com/android/billingclient/api/BillingClientStateListener"]
            __javacontext__ = "app"

            @java_method("(Lcom/android/billingclient/api/BillingResult;)V")
            def onBillingSetupFinished(self, result):
                if result.getResponseCode() == OK:
                    store.available = True
                    store._query_details()
                    store._query_purchases(report=False)

            @java_method("()V")
            def onBillingServiceDisconnected(self):
                store.available = False  # enableAutoServiceReconnection() reconnects on the next call

        updated = PurchasesUpdated()
        state = StateListener()
        self._listeners += [updated, state]
        pending = PendingPurchasesParams.newBuilder().enableOneTimeProducts().build()
        self.client = (BillingClient.newBuilder(activity).setListener(updated)
                       .enablePendingPurchases(pending).enableAutoServiceReconnection().build())
        self.client.startConnection(state)

    def _query_details(self):
        from jnius import PythonJavaClass, autoclass, java_method

        api = "com.android.billingclient.api."
        Params = autoclass(api + "QueryProductDetailsParams")
        Product = autoclass(api + "QueryProductDetailsParams$Product")
        ArrayList = autoclass("java.util.ArrayList")
        ProductType = autoclass(api + "BillingClient$ProductType")
        store = self

        class DetailsListener(PythonJavaClass):
            __javainterfaces__ = ["com/android/billingclient/api/ProductDetailsResponseListener"]
            __javacontext__ = "app"

            @java_method("(Lcom/android/billingclient/api/BillingResult;"
                         "Lcom/android/billingclient/api/QueryProductDetailsResult;)V")
            def onProductDetailsResponse(self, result, details_result):
                if result.getResponseCode() != OK:
                    return
                found = details_result.getProductDetailsList()
                for i in range(found.size()):
                    details = found.get(i)
                    if details.getProductId() == PRODUCT_ID:
                        store.details = details
                        offer = details.getOneTimePurchaseOfferDetails()
                        if offer is not None:
                            _later(store.on_price, offer.getFormattedPrice())

        products = ArrayList()
        products.add(Product.newBuilder().setProductId(PRODUCT_ID).setProductType(ProductType.INAPP).build())
        listener = DetailsListener()
        self._listeners.append(listener)
        self.client.queryProductDetailsAsync(Params.newBuilder().setProductList(products).build(), listener)

    def _query_purchases(self, report):
        from jnius import PythonJavaClass, autoclass, java_method

        api = "com.android.billingclient.api."
        Params = autoclass(api + "QueryPurchasesParams")
        ProductType = autoclass(api + "BillingClient$ProductType")
        store = self

        class PurchasesListener(PythonJavaClass):
            __javainterfaces__ = ["com/android/billingclient/api/PurchasesResponseListener"]
            __javacontext__ = "app"

            @java_method("(Lcom/android/billingclient/api/BillingResult;Ljava/util/List;)V")
            def onQueryPurchasesResponse(self, result, purchases):
                if result.getResponseCode() != OK:
                    if report:
                        _later(store.on_message, "Couldn't reach Google Play. Try again later.")
                    return
                owned = False
                for i in range(purchases.size() if purchases is not None else 0):
                    purchase = purchases.get(i)
                    if store._is_plus(purchase) and purchase.getPurchaseState() == PURCHASED:
                        owned = True
                        store._handle(purchase)
                if not owned:
                    # Play is the source of truth: this also takes Plus away after a refund.
                    _later(store.on_owned, False)
                    if report:
                        _later(store.on_message, "No Softslide Plus purchase found on this Google account")

        listener = PurchasesListener()
        self._listeners.append(listener)
        self.client.queryPurchasesAsync(Params.newBuilder().setProductType(ProductType.INAPP).build(), listener)

    def _launch(self):
        from android.runnable import run_on_ui_thread
        from jnius import autoclass

        api = "com.android.billingclient.api."
        FlowParams = autoclass(api + "BillingFlowParams")
        ProductParams = autoclass(api + "BillingFlowParams$ProductDetailsParams")
        ArrayList = autoclass("java.util.ArrayList")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        details = self.details

        @run_on_ui_thread  # Play requires launchBillingFlow on the UI thread
        def launch():
            builder = ProductParams.newBuilder().setProductDetails(details)
            offers = details.getOneTimePurchaseOfferDetailsList()
            if offers is not None and offers.size() > 0:
                builder = builder.setOfferToken(offers.get(0).getOfferToken())
            params = ArrayList()
            params.add(builder.build())
            result = self.client.launchBillingFlow(activity, FlowParams.newBuilder()
                                                   .setProductDetailsParamsList(params).build())
            if result.getResponseCode() not in (OK, USER_CANCELED):
                _later(self.on_message, "Couldn't open Google Play. Please try again.")

        launch()

    @staticmethod
    def _is_plus(purchase):
        products = purchase.getProducts()
        return any(products.get(i) == PRODUCT_ID for i in range(products.size()))

    def _handle(self, purchase):
        """Grant Plus for a completed purchase and acknowledge it (or Play refunds it after 3 days)."""
        if not self._is_plus(purchase):
            return
        state = purchase.getPurchaseState()
        if state == PENDING:
            _later(self.on_message, "Payment pending. Plus unlocks as soon as it completes.", True)
            return
        if state != PURCHASED:
            return
        _later(self.on_owned, True)
        if not purchase.isAcknowledged():
            from jnius import PythonJavaClass, autoclass, java_method

            Params = autoclass("com.android.billingclient.api.AcknowledgePurchaseParams")

            class AckListener(PythonJavaClass):
                __javainterfaces__ = ["com/android/billingclient/api/AcknowledgePurchaseResponseListener"]
                __javacontext__ = "app"

                @java_method("(Lcom/android/billingclient/api/BillingResult;)V")
                def onAcknowledgePurchaseResponse(self, result):
                    pass  # if this fails, the next start's purchase query acknowledges again

            listener = AckListener()
            self._listeners.append(listener)
            self.client.acknowledgePurchase(
                Params.newBuilder().setPurchaseToken(purchase.getPurchaseToken()).build(), listener)
